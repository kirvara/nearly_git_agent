# -*- coding: utf-8 -*-
"""Обход проекта и проверка синтаксиса всех .py файлов."""

from __future__ import annotations

import os
import py_compile

from core.files import FileSystemExplorer

from .checks import SyntaxIssue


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
            continue