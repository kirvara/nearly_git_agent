# -*- coding: utf-8 -*-
"""Единый барьер проверки кода: линтер (ruff) + fallback на py_compile.

Используется:
- при сохранении файла в Редакторе;
- при архивации (перед созданием архива);
- при коммите (перед git commit).

Режимы (mode):
- "strict" — блокирует при любых ошибках (style + warning + error).
- "soft"   — блокирует при warning + error (style игнорируется).
- "simple" — блокирует только при error (style + warning игнорируются).
"""

import os
import py_compile
import tempfile

from core.linter import get_summary, run_linter, should_block


def _fallback_syntax_check(file_path: str) -> list[dict]:
    """Fallback: проверка синтаксиса через py_compile.

    Возвращает список ошибок в том же формате, что run_linter:
    [{"code": "E999", "message": "...", "line": N, "col": 0, "severity": "error"}]
    """
    try:
        with tempfile.NamedTemporaryFile(suffix='.pyc', delete=False) as tmp:
            tmp_path = tmp.name
        py_compile.compile(file_path, cfile=tmp_path, doraise=True)
        os.unlink(tmp_path)
        return []
    except py_compile.PyCompileError as e:
        msg = str(e)
        # Пытаемся вытащить номер строки из сообщения
        line = 0
        for part in msg.split():
            if part.isdigit():
                line = int(part)
                break
        return [{
            'code': 'E999',
            'message': msg,
            'line': line,
            'col': 0,
            'severity': 'error',
        }]
    except Exception:
        return []


def check_file(file_path: str, mode: str = 'simple') -> tuple[bool, list[dict], dict]:
    """Проверить один файл.

    Возвращает (ok, errors, summary):
    - ok: True, если нет блокирующих ошибок (по mode);
    - errors: список ошибок (code, message, line, severity);
    - summary: {'style': N, 'warning': N, 'error': N}.
    """
    if not file_path.endswith('.py'):
        return True, [], {'style': 0, 'warning': 0, 'error': 0}

    errors = run_linter(file_path)

    # Fallback на py_compile, если ruff не установлен
    if not errors and not _ruff_available():
        errors = _fallback_syntax_check(file_path)

    summary = get_summary(errors)
    ok = not should_block(errors, mode)
    return ok, errors, summary


def check_files(files: list[str], mode: str = 'simple') -> tuple[bool, dict[str, list[dict]], dict]:
    """Проверить список файлов.

    Возвращает (ok, errors_by_file, summary):
    - ok: True, если все файлы прошли (по mode);
    - errors_by_file: {file_path: [errors]};
    - summary: общий {'style': N, 'warning': N, 'error': N}.
    """
    all_ok = True
    errors_by_file = {}
    total_summary = {'style': 0, 'warning': 0, 'error': 0}

    for f in files:
        ok, errors, summary = check_file(f, mode)
        if not ok:
            all_ok = False
        if errors:
            errors_by_file[f] = errors
            for k in total_summary:
                total_summary[k] += summary[k]

    return all_ok, errors_by_file, total_summary


def _ruff_available() -> bool:
    """Проверить, установлен ли ruff."""
    import shutil
    return shutil.which('ruff') is not None