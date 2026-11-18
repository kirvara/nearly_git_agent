"""Линтер для проверки Python-файлов (на базе ruff) и Markdown (pymarkdown).

Для Python запускает `ruff check --output-format json`, парсит результат
и классифицирует ошибки по категориям: style, warning, error.

Категории (по общепринятым стандартам, как в PyCharm/Spyder):
- style: длина строки, пробелы, сортировка импортов, docstring,
  именование, сложность.
- warning: неиспользуемые импорты (F401), неиспользуемые переменные
  (F841), переопределения (F811), bare except (E722), invalid escape (W605),
  f-string без плейсхолдеров (F541).
- error: критические ошибки (undefined name F821, syntax error E999,
  IO error E902, break/yield/return вне функции, default except not last).

Для Markdown используется pymarkdown (пакет pymarkdownlnt), формат
результата тот же: список словарей code/message/line/col/severity.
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

# Расширения Markdown-файлов.
_MD_EXTENSIONS = ('.md', '.markdown')

# MD-правила, отключённые по умолчанию (для Markdown они вредны):
# MD013 — длина строки (каждый абзац стал бы Style-мусором),
# MD041 — «первая строка обязана быть заголовком» (заметки без заголовка валидны).
_MD_DISABLED_RULES = ('md013', 'md041')

# MD-правила, считающиеся нарушением структуры (warning, а не style).
_MD_WARNING_RULES = {
    'MD001',  # уровни заголовков увеличиваются не на 1
    'MD025',  # несколько заголовков верхнего уровня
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


def _classify_md(rule_id: str) -> str:
    """Определить категорию ошибки по коду pymarkdown (MD001 и т.п.).

    Возвращает: 'error', 'warning' или 'style'.
    """
    rid = (rule_id or '').upper()
    if rid in _MD_WARNING_RULES:
        return 'warning'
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


def run_markdown_linter_text(text: str, file_path: str = 'buffer.md') -> list[dict]:
    """Прогнать pymarkdown по ТЕКСТУ из буфера редактора.

    Формат результата — тот же, что у run_linter_text:
    [{'code': ..., 'message': ..., 'line': ..., 'col': ..., 'severity': ...}].

    Схема категорий:
    - error:   критические ошибки сканирования (critical_errors);
    - warning: нарушения структуры (MD001, MD025) и ошибки pragma;
    - style:   все остальные MD-правила.
    Если pymarkdownlnt не установлен — тихо возвращает []
    (как ruff при FileNotFoundError).
    """
    if not text:
        return []

    try:
        from pymarkdown.api import PyMarkdownApi, PyMarkdownApiException
    except ImportError:
        return []

    api = PyMarkdownApi(inherit_logging=False)
    for rule in _MD_DISABLED_RULES:
        api = api.disable_rule_by_identifier(rule)
    # Критические ошибки собираем в результат, а не роняем редактор исключением.
    api = api.enable_continue_on_error()

    errors: list[dict] = []
    try:
        result = api.scan_string(text)
    except PyMarkdownApiException:
        # Сканирование не прошло (например, старая версия API) — тихо.
        return []

    for failure in result.scan_failures:
        errors.append({
            'code': failure.rule_id or '',
            'message': f"{failure.rule_id}: {failure.rule_description}",
            'line': failure.line_number or 0,
            'col': failure.column_number or 0,
            'severity': _classify_md(failure.rule_id),
        })

    for pragma in result.pragma_errors:
        line = getattr(pragma, 'line_number', 0) or 0
        errors.append({
            'code': 'MD-PRAGMA',
            'message': f"Ошибка pragma: {getattr(pragma, 'pragma_error', '')}",
            'line': line,
            'col': 0,
            'severity': 'warning',
        })

    for critical in result.critical_errors:
        line = getattr(critical, 'line_number', 0) or 0
        errors.append({
            'code': 'MD-CRITICAL',
            'message': str(critical),
            'line': line,
            'col': 0,
            'severity': 'error',
        })

    return errors


def run_linter(file_path: str) -> list[dict]:
    """Запустить линтер для файла и вернуть список ошибок.

    Возвращает список словарей:
        {
            "code": "E501",
            "message": "line too long",
            "line": 15,
            "col": 80,
            "severity": "style" | "warning" | "error",
        }

    Для .md/.markdown — pymarkdown, для .py — ruff.
    Если линтер не установлен или файл другого типа — возвращает [].
    """
    if not os.path.isfile(file_path):
        return []

    if file_path.lower().endswith(_MD_EXTENSIONS):
        try:
            with open(file_path, encoding='utf-8') as fh:
                text = fh.read()
        except OSError:
            return []
        return run_markdown_linter_text(text, file_path)

    if not file_path.endswith('.py'):
        return []

    return _run_ruff(['ruff', 'check', '--output-format', 'json', file_path])


def run_linter_text(text: str, file_path: str = 'buffer.py') -> list[dict]:
    """Прогнать линтер по ТЕКСТУ из буфера редактора (не по файлу на диске).

    Для Python `--stdin-filename` нужен, чтобы ruff применил конфиг проекта
    (пер-файловые игноры и т.п.) и показывал пути файла, а не '-'.
    Для Markdown используется pymarkdown (scan_string по тексту из памяти).
    """
    if file_path.lower().endswith(_MD_EXTENSIONS):
        return run_markdown_linter_text(text, file_path)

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