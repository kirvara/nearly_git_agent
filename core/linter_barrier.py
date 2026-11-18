"""Единый барьер проверки кода: линтер (ruff) + fallback на compile().

Используется:
- при сохранении файла в Редакторе;
- при архивации (перед созданием архива);
- при коммите (перед git commit).

Режимы (mode):
- "strict" — блокирует при любых ошибках (style + warning + error).
- "soft"   — блокирует при warning + error (style игнорируется).
- "simple" — блокирует только при error (style + warning игнорируются).

Типы файлов:
- .py         — ruff (с fallback на compile(), если ruff недоступен);
- .md/.markdown — pymarkdown (fallback не нужен: при отсутствии
  пакета проверка тихо возвращает пусто).
"""

from core.linter import get_summary, run_linter, run_linter_text, should_block

_PY_EXTENSIONS = ('.py',)
_MD_EXTENSIONS = ('.md', '.markdown')


def _is_python(path: str) -> bool:
    """Проверить, является ли файл Python-файлом."""
    return path.lower().endswith(_PY_EXTENSIONS)


def _is_markdown(path: str) -> bool:
    """Проверить, является ли файл Markdown-файлом."""
    return path.lower().endswith(_MD_EXTENSIONS)


def _fallback_syntax_text(text: str, file_path: str) -> list[dict]:
    """Fallback: проверка ТЕКСТА через compile() (когда ruff недоступен).

    Возвращает список ошибок в том же формате, что run_linter.
    """
    try:
        compile(text, file_path, 'exec')
        return []
    except SyntaxError as e:
        return [{
            'code': 'E999',
            'message': str(e),
            'line': e.lineno or 0,
            'col': e.offset or 0,
            'severity': 'error',
        }]
    except ValueError:
        # Например, нулевой байт в исходнике
        return [{
            'code': 'E999',
            'message': f'Не удалось скомпилировать: {file_path}',
            'line': 0,
            'col': 0,
            'severity': 'error',
        }]


def check_file(file_path: str, mode: str = 'simple') -> tuple[bool, list[dict], dict]:
    """Проверить файл на диске (для коммита/архивации).

    Возвращает (ok, errors, summary).
    """
    if not (_is_python(file_path) or _is_markdown(file_path)):
        return True, [], {'style': 0, 'warning': 0, 'error': 0}

    errors = run_linter(file_path)

    # Fallback на compile(), если ruff не установлен (только для Python)
    if _is_python(file_path) and not errors and not _ruff_available():
        try:
            with open(file_path, encoding='utf-8') as fh:
                errors = _fallback_syntax_text(fh.read(), file_path)
        except OSError:
            errors = []

    summary = get_summary(errors)
    ok = not should_block(errors, mode)
    return ok, errors, summary


def check_text(text: str, file_path: str, mode: str = 'simple') -> tuple[bool, list[dict], dict]:
    """Проверить СОДЕРЖИМОЕ буфера редактора (до записи на диск).

    Возвращает тот же формат, что check_file:
    - ok: True, если нет блокирующих ошибок (по mode);
    - errors: список ошибок (code, message, line, col, severity);
    - summary: {'style': N, 'warning': N, 'error': N}.
    """
    if not (_is_python(file_path) or _is_markdown(file_path)):
        return True, [], {'style': 0, 'warning': 0, 'error': 0}

    errors = run_linter_text(text, file_path)

    # Fallback на compile(), если ruff не установлен (только для Python)
    if _is_python(file_path) and not errors and not _ruff_available():
        errors = _fallback_syntax_text(text, file_path)

    summary = get_summary(errors)
    ok = not should_block(errors, mode)
    return ok, errors, summary


def check_files(files: list[str], mode: str = 'simple') -> tuple[bool, dict[str, list[dict]], dict]:
    """Проверить список файлов (для коммита/архивации).

    Возвращает (ok, errors_by_file, summary).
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