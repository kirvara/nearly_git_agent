# -*- coding: utf-8 -*-
"""L4: проверка стиля и конвенций (PEP8 + CONVENTIONS).

Правила:
- табы в отступах — error (PEP8);
- эмодзи в .py — error (любой эмодзи рано или поздно
  попадёт в вывод и сломает CP866-консоль);
- имена def/class/var — warning (PEP8: snake_case/PascalCase/UPPER_CASE);
- docstrings у публичных def/class — warning (PEP8);
- docstring без русского (CONVENTIONS) — warning;
- хардкод абсолютных путей — warning;
- длина строки > 100 — warning.

Кодировка (# -*- coding: utf-8 -*-) не проверяется: валидируется в редакторе.
Пустые строки вокруг def/class в v1 пропускаем (шумно на первом прогоне).
"""

import ast
import os
import re
from typing import Iterable, List, Optional

from .base import VerifyIssue, VerifyReport, LEVEL_ERROR, LEVEL_WARNING

_SKIP_DIRS = {'.git', '__pycache__', 'vault', 'backups', 'dist', 'build', '.venv', 'venv', 'htmlcov'}
_MAX_LINE = 100

_EMOJI_RE = re.compile(
    '[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]'
)
_HARD_PATH_RE = re.compile(r'^[A-Za-z]:[\\/]')
_SNAKE_RE = re.compile(r'^[a-z_][a-z0-9_]*$')
_PASCAL_RE = re.compile(r'^[A-Z][A-Za-z0-9]*$')
_UPPER_RE = re.compile(r'^[A-Z][A-Z0-9_]*$')
_CYR_RE = re.compile('[А-Яа-яЁё]')


def _iter_py_files(root: str) -> Iterable[str]:
    """Перечислить .py файлы, пропуская служебные каталоги."""
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            if name.endswith('.py'):
                yield os.path.join(base, name)


def _read_utf8(path: str) -> Optional[str]:
    """Прочитать файл байтово как UTF-8. None — если не читается."""
    try:
        with open(path, 'rb') as f:
            return f.read().decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return None


def _is_public(name: str) -> bool:
    """Публичное имя (не начинается с _)."""
    return bool(name) and not name.startswith('_')


def _check_file(path: str, project_root: str) -> List[VerifyIssue]:
    """Проверить один файл по правилам стиля."""
    issues = []
    rel = os.path.relpath(path, project_root).replace(os.sep, '/')
    text = _read_utf8(path)
    if text is None:
        issues.append(VerifyIssue(LEVEL_ERROR, 'STYLE_UNREADABLE', rel, 'Файл не читается как UTF-8'))
        return issues

    lines = text.splitlines()

    # 1. Табы в отступах
    for i, line in enumerate(lines, 1):
        stripped = line.lstrip(' \t')
        if line[:len(line) - len(stripped)].startswith('\t'):
            issues.append(VerifyIssue(LEVEL_ERROR, 'STYLE_TAB', rel, 'Таб в отступе (PEP8)', i))
            break

    # 2. Длина строки > 100
    for i, line in enumerate(lines, 1):
        if len(line) > _MAX_LINE:
            issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_LONG_LINE', rel,
                                      f'Длина {len(line)} > {_MAX_LINE}', i))

    # 3. Эмодзи в любой строке файла (не только в коде)
    for i, line in enumerate(lines, 1):
        if _EMOJI_RE.search(line):
            issues.append(VerifyIssue(LEVEL_ERROR, 'STYLE_EMOJI', rel,
                                      'Эмодзи в файле (ломает CP866-вывод)', i))
            break

    # 4-5. Имена и docstrings — через AST
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        tree = None

    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if _is_public(node.name) and not _SNAKE_RE.match(node.name):
                    issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_NAME_FUNC', rel,
                                              f'Функция не в snake_case: {node.name}', node.lineno))
            elif isinstance(node, ast.ClassDef):
                if _is_public(node.name) and not _PASCAL_RE.match(node.name):
                    issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_NAME_CLASS', rel,
                                              f'Класс не в PascalCase: {node.name}', node.lineno))
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and _is_public(t.id) and not (_SNAKE_RE.match(t.id) or _UPPER_RE.match(t.id)):
                        issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_NAME_VAR', rel,
                                                  f'Переменная не в snake_case: {t.id}', node.lineno))

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and _is_public(node.name):
                doc = ast.get_docstring(node)
                if not doc:
                    issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_NO_DOCSTRING', rel,
                                              f'Нет docstring у {node.name}', node.lineno))
                elif not _CYR_RE.search(doc):
                    issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_DOC_RU', rel,
                                              f'Docstring без русского текста: {node.name}', node.lineno))

    # 6. Хардкод путей (по строкам, включая литералы)
    for i, line in enumerate(lines, 1):
        for m in re.finditer(r'[\'"]([A-Za-z]:[\\/][^\'"]*)[\'"]', line):
            if _HARD_PATH_RE.match(m.group(1)):
                issues.append(VerifyIssue(LEVEL_WARNING, 'STYLE_HARD_PATH', rel,
                                          f'Хардкод пути: {m.group(1)}', i))

    return issues


def check_style(project_root: str, scope: Optional[List[str]] = None) -> VerifyReport:
    """Проверить стиль/PEP8 в проекте.

    scope=None — весь проект (core/, ui/, tests/, main.py).
    scope=[пути] — только указанные (режим dynamic).
    """
    report = VerifyReport()
    if scope is not None:
        files = []
        for p in scope:
            full = p if os.path.isabs(p) else os.path.join(project_root, p)
            if full.endswith('.py') and os.path.exists(full):
                files.append(full)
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
        report.issues.extend(_check_file(path, project_root))
    return report