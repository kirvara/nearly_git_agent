"""Линтер для проверки Python-файлов (на базе ruff).

Запускает `ruff check --output-format json`, парсит результат
и классифицирует ошибки по категориям: style, warning, error.

Категории (по общепринятым стандартам, как в PyCharm/Spyder):
- style: длина строки, пробелы, сортировка импортов, docstring,
  именование, сложность.
- warning: неиспользуемые импорты (F401), неиспользуемые переменные
  (F841), переопределения (F811), bare except (E722), invalid escape (W605),
  f-string без плейсхолдеров (F541).
- error: критические ошибки (undefined name F821, syntax error E999,
  IO error E902, break/yield/return вне функции, default except not last).
"""

import json
import os
import subprocess

# Коды, которые считаются критическими (error).
_ERROR_CODES = {
    'F821',  # undefined name
    'E999',  # syntax error
    'E902',  # IO error
    'F702',  # break outside loop
    'F704',  # yield outside function
    'F706',  # return outside function
    'F707',  # default except not last
}

# Коды, которые считаются предупреждениями (warning).
_WARNING_CODES = {
    'F401',  # unused import
    'F841',  # unused variable
    'F811',  # redefinition of unused name
    'W605',  # invalid escape sequence
    'F541',  # f-string without placeholders
    'E722',  # bare except
}


def _classify(code: str) -> str:
    """Определить категорию ошибки по коду ruff.

    Возвращает: 'error', 'warning' или 'style'.
    """
    if code in _ERROR_CODES:
        return 'error'
    if code in _WARNING_CODES:
        return 'warning'
    # Всё остальное (E, W, F, C, D, I, UP, N) — style
    return 'style'


def _parse_ruff_output(raw: str) -> list[dict]:
    """Распарсить JSON-вывод ruff в список ошибок."""
    raw = (raw or '').strip()
    if not raw:
        return []
    # Убираем BOM, если есть
    raw = raw.lstrip('\ufeff')

    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []

    if not isinstance(data, list):
        return []

    errors = []
    for item in data:
        code = item.get('code') or ''
        message = item.get('message') or ''
        location = item.get('location') or {}
        line = location.get('row') or 0
        col = location.get('column') or 0
        errors.append({
            'code': code,
            'message': message,
            'line': line,
            'col': col,
            'severity': _classify(code),
        })
    return errors


def _run_ruff(args: list[str], input_text: str | None = None) -> list[dict]:
    """Запустить ruff с указанными аргументами и распарсить вывод.

    ruff может писать JSON в stdout или stderr.
    """
    try:
        result = subprocess.run(
            args,
            input=input_text,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=30,
            check=False,  # код возврата ruff не анализируем: ошибки парсим из JSON
        )
    except FileNotFoundError:
        # ruff не установлен — тихо возвращаем пусто
        return []
    except subprocess.TimeoutExpired:
        return []

    raw = (result.stdout or '').strip()
    if not raw:
        raw = (result.stderr or '').strip()
    return _parse_ruff_output(raw)


def run_linter(file_path: str) -> list[dict]:
    """Запустить ruff для файла и вернуть список ошибок.

    Возвращает список словарей:
        {
            "code": "E501",
            "message": "line too long",
            "line": 15,
            "col": 80,
            "severity": "style" | "warning" | "error",
        }

    Если ruff не установлен или файл не .py — возвращает [].
    """
    if not file_path.endswith('.py'):
        return []
    if not os.path.isfile(file_path):
        return []

    return _run_ruff(['ruff', 'check', '--output-format', 'json', file_path])


def run_linter_text(text: str, file_path: str = 'buffer.py') -> list[dict]:
    """Прогнать линтер по ТЕКСТУ из буфера редактора (не по файлу на диске).

    `--stdin-filename` нужен, чтобы ruff применил конфиг проекта
    (пер-файловые игноры и т.п.) и показывал пути файла, а не '-'.
    """
    if not file_path.endswith('.py'):
        return []

    return _run_ruff(
        ['ruff', 'check', '--stdin-filename', file_path,
         '--output-format', 'json', '-'],
        input_text=text,
    )


def get_summary(errors: list[dict]) -> dict:
    """Вернуть счётчики по категориям: {'style': N, 'warning': N, 'error': N}."""
    summary = {'style': 0, 'warning': 0, 'error': 0}
    for e in errors:
        sev = e.get('severity', 'style')
        if sev in summary:
            summary[sev] += 1
    return summary


def should_block(errors: list[dict], mode: str = 'simple') -> bool:
    """Проверить, нужно ли блокировать коммит/архив.

    mode:
    - "strict" — блокирует при любых ошибках (style + warning + error).
    - "soft"   — блокирует при warning + error (style игнорируется).
    - "simple" — блокирует только при error (style + warning игнорируются).
    """
    summary = get_summary(errors)
    if mode == 'strict':
        return (summary['style'] + summary['warning'] + summary['error']) > 0
    if mode == 'soft':
        return (summary['warning'] + summary['error']) > 0
    # simple (и fallback)
    return summary['error'] > 0