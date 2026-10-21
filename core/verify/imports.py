# -*- coding: utf-8 -*-
"""L3: проверка импортов через AST.

Обходит .py проекта, собирает import/from ... import и проверяет,
что целевые модули проекта существуют. Ловит «мёртвые» импорты
после рефакторинга (например, забытый from .checks import SyntaxIssue).
"""

import ast
import os
import sys
from typing import Iterable, List, Optional

from .base import VerifyIssue, VerifyReport, LEVEL_ERROR, LEVEL_WARNING

# Внешние (не stdlib) пакеты, которые разрешены. Дополнять по мере надобности.
_EXTERNAL_ALLOW = set()

# Каталоги, которые не обходим.
_SKIP_DIRS = {'.git', '__pycache__', 'vault', 'backups', 'dist', 'build', '.venv', 'venv'}


def _iter_py_files(root: str) -> Iterable[str]:
    """Рекурсивно перечислить .py файлы, пропуская служебные каталоги."""
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            if name.endswith('.py'):
                yield os.path.join(base, name)


def _module_exists(project_root: str, dotted: str) -> bool:
    """Проверить, что модуль проекта существует (пакет или .py)."""
    rel = dotted.replace('.', os.sep)
    pkg = os.path.join(project_root, rel, '__init__.py')
    mod = os.path.join(project_root, rel + '.py')
    return os.path.exists(pkg) or os.path.exists(mod)


def _resolve_relative(file_path: str, project_root: str, level: int, module: Optional[str]) -> Optional[str]:
    """Разрешить относительный импорт (from .x import y) в модуль проекта."""
    pkg_dir = os.path.dirname(file_path)
    for _ in range(max(level - 1, 0)):
        pkg_dir = os.path.dirname(pkg_dir)
    rel_to_root = os.path.relpath(pkg_dir, project_root)
    parts = [] if rel_to_root == '.' else rel_to_root.split(os.sep)
    if module:
        parts.extend(module.split('.'))
    return '.'.join(parts) if parts else None


def _is_stdlib(name: str) -> bool:
    """Является ли верхнеуровневый модуль частью stdlib."""
    top = name.split('.')[0]
    names = getattr(sys, 'stdlib_module_names', None)
    if names is not None:
        return top in names
    return top in {'sys', 'os', 'ast', 're', 'json', 'uuid', 'datetime', 'typing', 'dataclasses', 'unittest', 'tempfile', 'subprocess', 'pathlib'}


def check_imports(project_root: str, scope: Optional[List[str]] = None) -> VerifyReport:
    """Проверить импорты в проекте.

    scope=None — весь проект (core/, ui/, tests/, main.py).
    scope=[файлы] — только перечисленные (режим dynamic).
    """
    report = VerifyReport()
    if scope is not None:
        files = [os.path.join(project_root, f) if not os.path.isabs(f) else f for f in scope]
        files = [f for f in files if f.endswith('.py') and os.path.exists(f)]
    else:
        files = []
        for sub in ('core', 'ui', 'tests'):
            sub_path = os.path.join(project_root, sub)
            if os.path.isdir(sub_path):
                files.extend(_iter_py_files(sub_path))
        main_py = os.path.join(project_root, 'main.py')
        if os.path.exists(main_py):
            files.append(main_py)

    for path in files:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                src = f.read()
        except Exception as e:
            report.issues.append(VerifyIssue(LEVEL_ERROR, 'IMPORT_UNREADABLE', path, str(e)))
            continue
        try:
            tree = ast.parse(src, filename=path)
        except SyntaxError as e:
            report.issues.append(VerifyIssue(LEVEL_ERROR, 'IMPORT_SYNTAX_ERROR', path, f'Синтаксическая ошибка: {e.msg}', e.lineno or 0))
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split('.')[0]
                    if _is_stdlib(top) or top in _EXTERNAL_ALLOW:
                        continue
                    if not _module_exists(project_root, alias.name.split('.')[0]) and not _module_exists(project_root, alias.name):
                        report.issues.append(VerifyIssue(LEVEL_ERROR, 'IMPORT_MISSING', path, f'Модуль не найден: {alias.name}', node.lineno))
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    target = _resolve_relative(path, project_root, node.level, node.module)
                else:
                    target = node.module
                if not target:
                    continue
                top = target.split('.')[0]
                if _is_stdlib(top) or top in _EXTERNAL_ALLOW:
                    continue
                if not _module_exists(project_root, target):
                    report.issues.append(VerifyIssue(LEVEL_ERROR, 'IMPORT_MISSING', path, f'Модуль не найден: {target}', node.lineno))

    return report