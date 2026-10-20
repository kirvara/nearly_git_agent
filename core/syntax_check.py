# -*- coding: utf-8 -*-
"""Проверка синтаксиса всех .py файлов проекта.

Использует py_compile (stdlib, не выполняет код — только парсит).

Обход — через FileSystemExplorer из core.files, чтобы уважать
IGNORED_DIRS и IGNORED_PATTERNS (те же, что при архивации).
Список исключений НЕ дублируется.

Не зависит от tkinter.
"""

from __future__ import annotations

import os
import py_compile
from dataclasses import dataclass

from core.files import FileSystemExplorer


@dataclass(frozen=True)
class SyntaxIssue:
    """Одна ошибка синтаксиса в файле."""
    rel_path: str          # относительно project_root, через '/'
    message: str           # текст ошибки от py_compile


def check_syntax(project_root: str | os.PathLike) -> list[SyntaxIssue]:
    """Проверить синтаксис всех .py в проекте.

    Возвращает список ошибок (пустой, если всё хорошо).
    Исключений не бросает: недоступные файлы пропускаются.
    """
    root = os.path.abspath(project_root)
    explorer = FileSystemExplorer(root)

    issues: list[SyntaxIssue] = []
    _walk(explorer, root, "", issues)
    issues.sort(key=lambda i: i.rel_path)
    return issues


def _walk(
    explorer: FileSystemExplorer,
    root: str,
    rel_dir: str,
    issues: list[SyntaxIssue],
) -> None:
    """Рекурсивный обход директории. Накапливает ошибки в issues."""
    for entry in explorer.list_dir(rel_dir):
        if entry.is_dir:
            _walk(explorer, root, entry.rel_path, issues)
            continue

        if not entry.name.endswith(".py"):
            continue

        full_path = os.path.join(root, entry.rel_path.replace("/", os.sep))
        try:
            py_compile.compile(full_path, doraise=True)
        except py_compile.PyCompileError as e:
            issues.append(SyntaxIssue(
                rel_path=entry.rel_path,
                message=str(e),
            ))
        except (OSError, ValueError):
            # Файл исчез между scandir и компиляцией, или кодировка
            # имени не влезла — не наша забота, пропускаем.
            continue


# ---------------------------------------------------------------------------
# Проверка одного файла по тексту (для редактора, без записи на диск)
# ---------------------------------------------------------------------------

def check_text(text: str, filename: str = '<editor>') -> str | None:
    """Проверить синтаксис Python-текста.

    Возвращает None, если всё хорошо, иначе строку с описанием ошибки
    вида 'filename:line: message'.

    Использует compile() — НЕ выполняет код, только парсит.
    """
    try:
        compile(text, filename, 'exec')
    except SyntaxError as e:
        line = e.lineno if e.lineno is not None else '?'
        msg = e.msg or 'синтаксическая ошибка'
        return f'{filename}:{line}: {msg}'
    except ValueError as e:
        # Например, нулевой байт в исходнике (compile ругается ValueError).
        return f'{filename}: {e}'
    return None


def check_json(text: str, filename: str = '<editor>') -> str | None:
    """Проверить структуру JSON-текста.

    Возвращает None, если всё хорошо, иначе строку с описанием ошибки
    вида 'filename:line: message'.
    """
    import json
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        line = e.lineno if e.lineno is not None else '?'
        return f'{filename}:{line}: {e.msg}'
    return None


# ---------------------------------------------------------------------------
# Сбор ошибок для редактора (.py и .md с блоками ```python)
# ---------------------------------------------------------------------------

def collect_editor_errors(
    text: str,
    full_path: str,
    rel_path: str = 'файл',
) -> list[str]:
    """Собрать ошибки синтаксиса для текста редактора.

    Поддерживает:
      - .py  — проверяется весь текст целиком;
      - .md  — проверяются все блоки ```python ... ``` по отдельности;
      - прочие расширения — возвращается пустой список.

    Чистая функция: не знает про tkinter, не пишет на диск.
    Возвращает список строк вида 'файл:строка: сообщение'.
    Пустой список — ошибок нет (или проверка неприменима).
    """
    import re

    if full_path.endswith('.md'):
        blocks = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
        errors: list[str] = []
        for i, block in enumerate(blocks):
            err = check_text(block, f'{rel_path} (блок {i + 1})')
            if err:
                errors.append(err)
        return errors

    if full_path.endswith('.py'):
        err = check_text(text, rel_path)
        return [err] if err else []

    return []


# ---------------------------------------------------------------------------
# Единый барьер: сохранение / коммит / архивация
# ---------------------------------------------------------------------------

def ensure_clean(
    text: str,
    full_path: str,
    rel_path: str = 'файл',
) -> str | None:
    """Барьер: None, если синтаксис чистый; иначе готовое сообщение для UI.

    Единая точка проверки для сохранения, коммита и архивации.
    Сообщение уже на русском и содержит номера строк.
    """
    errors = collect_editor_errors(text, full_path, rel_path)
    if not errors:
        return None

    head = 'Операция отменена: найдены ошибки синтаксиса.'
    body = '\n'.join(errors[:10])
    if len(errors) > 10:
        body += f'\n...и ещё {len(errors) - 10}'
    return head + '\n\n' + body
def ensure_clean_files(
    files: list[tuple[str, str]],
) -> list[str]:
    """Проверить список изменённых файлов перед коммитом/архивацией.

    Принимает список кортежей (full_path, rel_path).
    Возвращает список сообщений об ошибках. Пустой список — всё чисто.
    """
    errors: list[str] = []
    for full_path, rel_path in files:
        # Проверяем только .py и .md, как в редакторе
        if not (full_path.endswith('.py') or full_path.endswith('.md')):
            continue

        try:
            # Читаем файл как текст. errors='replace' чтобы не падать
            # на бинарных/сломанных файлах (compile сам выдаст ошибку).
            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()

            err = ensure_clean(text, full_path, rel_path)
            if err:
                errors.append(err)
        except OSError:
            # Файл удалён или недоступен — пропускаем.
            # Если он должен был быть в коммите, git сам об этом скажет.
            continue

    return errors