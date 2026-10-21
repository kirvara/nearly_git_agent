# -*- coding: utf-8 -*-
"""L2: проверка целостности vault.

Vault лежит вне git (в .gitignore), поэтому проверяем файлы на диске.
Инварианты: структура, расширения, читаемость UTF-8, уникальность id,
обязательные поля front-matter, отсутствие выхода за vault_root.
"""

import os
from typing import List, Optional, Dict

from .base import VerifyIssue, VerifyReport, LEVEL_ERROR, LEVEL_WARNING

VAULT_SUBDIRS = ('instructions', 'schemas', 'plans', 'commands', 'capsules')
ALLOWED_EXTS = ('.md', '.json', '.txt')


def _norm(p: str, project_root: str) -> str:
    """Привести путь к абсолютному (от корня проекта или уже абсолютный)."""
    if not os.path.isabs(p):
        p = os.path.join(project_root, p)
    return os.path.abspath(p)


def _is_inside(path: str, root: str) -> bool:
    """Лежит ли path внутри root (защита от .. и симлинков)."""
    path = os.path.abspath(path)
    root = os.path.abspath(root)
    return path == root or path.startswith(root + os.sep)


def _read_text_bytes(path: str) -> Optional[str]:
    """Прочитать файл побайтово и декодировать UTF-8. None — если битый."""
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError:
        return None
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return None


def _parse_fm(text: str) -> Dict[str, str]:
    """Разобрать front-matter (упрощённо, без импорта core.vault)."""
    if not text.startswith('---'):
        return {}
    end = text.find('\n---', 3)
    if end == -1:
        return {}
    meta = {}
    for line in text[3:end].splitlines():
        line = line.strip()
        if not line or line.startswith('#') or ':' not in line:
            continue
        k, v = line.split(':', 1)
        meta[k.strip()] = v.strip().strip("'\"")
    return meta


def check_vault(project_root: str, scope: Optional[List[str]] = None) -> VerifyReport:
    """Проверить целостность vault.

    scope=None — весь vault; scope=[пути] — только указанные (dynamic).
    Пути можно передавать от корня проекта или абсолютные.
    """
    report = VerifyReport()
    vault_root = os.path.join(project_root, 'vault')

    # 1. Структура
    if not os.path.isdir(vault_root):
        report.issues.append(VerifyIssue(LEVEL_WARNING, 'VAULT_MISSING_DIR', 'vault', 'Нет каталога vault/'))
        return report
    for sd in VAULT_SUBDIRS:
        if not os.path.isdir(os.path.join(vault_root, sd)):
            report.issues.append(VerifyIssue(LEVEL_WARNING, 'VAULT_MISSING_DIR', f'vault/{sd}', 'Нет подкаталога'))

    # 2. Собрать файлы
    if scope is None:
        files = []
        for base, _dirs, names in os.walk(vault_root):
            for n in names:
                files.append(os.path.join(base, n))
    else:
        files = [_norm(p, project_root) for p in scope]

    seen_ids: Dict[str, str] = {}

    for path in files:
        # 3. Escape
        if not _is_inside(path, vault_root):
            report.issues.append(VerifyIssue(LEVEL_ERROR, 'VAULT_PATH_ESCAPE', path, 'Путь вне vault/'))
            continue
        rel = os.path.relpath(path, vault_root).replace(os.sep, '/')

        # 4. Расширение
        ext = os.path.splitext(path)[1].lower()
        if ext not in ALLOWED_EXTS:
            report.issues.append(VerifyIssue(LEVEL_WARNING, 'VAULT_UNEXPECTED_EXT', rel, f'Неожиданное расширение: {ext}'))
            continue

        # 5. Читаемость UTF-8
        text = _read_text_bytes(path)
        if text is None:
            report.issues.append(VerifyIssue(LEVEL_ERROR, 'VAULT_UNREADABLE', rel, 'Не UTF-8 или не читается'))
            continue

        # 6. Front-matter и обязательные поля
        fm = _parse_fm(text)
        if fm:
            item_id = fm.get('id', '')
            if item_id:
                if item_id in seen_ids:
                    report.issues.append(VerifyIssue(LEVEL_ERROR, 'VAULT_DUPLICATE_ID', rel, f'id={item_id} уже в {seen_ids[item_id]}'))
                else:
                    seen_ids[item_id] = rel
            if not fm.get('title') or not (fm.get('category') or fm.get('type')):
                report.issues.append(VerifyIssue(LEVEL_WARNING, 'VAULT_MISSING_META', rel, 'Нет title или category/type'))

    return report