# -*- coding: utf-8 -*-
"""Прикладной слой версионирования (NGA).

Соединяет:
  - core.git_ops    — хеш HEAD, содержимое файла из ревизии, файлы коммита;
  - core.versioning — процент изменений и новая версия X.Y.Z;
  - core.version_store — чтение/запись .nga_versions.json.

Чистая математика остаётся в versioning.py. Здесь — только
оркестровка: после успешного коммита пересчитать версии
изменённых файлов и сохранить их.

Предыдущее содержимое берётся из git (<hash>^:<path>).
Новый файл (нет в родителе) -> версия 0.0.1 (Z+1 от 0.0.0).
Удалённый файл (нет на диске) -> не версионируется (пропускается).
"""

import os

from core import git_ops
from core import version_store
from core.versioning import (
    calculate_change_percent,
    compute_new_version,
)
from core.git_ops import git_commit_files


def _read_worktree_file(project_root, rel_path):
    """Прочитать файл с диска как UTF-8. None, если нет/не читается."""
    full = os.path.join(str(project_root), rel_path.replace('/', os.sep))
    try:
        with open(full, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


def update_versions_after_commit(project_root, commit_hash=None, cwd=None):
    """Пересчитать версии файлов после коммита и сохранить.

    project_root — корень проекта (абсолютный путь).
    commit_hash  — хеш нового коммита; если None — берётся HEAD.
    cwd          — рабочая директория для git (по умолчанию project_root).

    Возвращает dict:
      {'updated': {path: new_version, ...},
       'skipped': [path, ...],
       'saved': bool,
       'total_count': int,
       'program_version': str | None,
       'cwd': ...}
    """
    if cwd is None:
        cwd = project_root

    head = commit_hash or git_ops.git_head_hash(cwd=cwd)
    if not head:
        return {
            'updated': {},
            'skipped': [],
            'saved': False,
            'total_count': 0,
            'program_version': None,
        }

    parent = f'{head}^'

    # Файлы коммита — из самого коммита (после коммита git status пуст).
    files = git_commit_files(head, cwd=cwd)

    versions_path = version_store.get_versions_path(project_root)
    data = version_store.load_versions(versions_path)

    updated = {}
    skipped = []

    for rel in files:
        # Новое содержимое — с диска.
        new_content = _read_worktree_file(project_root, rel)
        if new_content is None:
            skipped.append(rel)
            continue

        # Старое содержимое — из родителя коммита.
        old_result = git_ops.git_show_file(parent, rel, cwd=cwd)
        old_content = old_result.get('content')

        if old_content is None:
            # Файла не было в родителе -> новый файл: Z+1 от 0.0.0.
            # Процент < THRESHOLD_Y, чтобы попасть в Z-ветку, а не в X.
            new_version = compute_new_version('0.0.0', 0.01)
        else:
            change = calculate_change_percent(old_content, new_content)
            current = version_store.get_file_version(data, rel)
            new_version = compute_new_version(current, change)

        version_store.set_file_version(data, rel, new_version)
        updated[rel] = new_version

    # Глобальная версия программы: доля обновлённых файлов
    # от всех трекаемых файлов.
    total_count = 0
    program_version = None
    if updated:
        total = git_ops.git_ls_files(cwd=cwd)
        total_count = len(total)
        if total_count > 0:
            fraction = len(updated) / total_count
            current_program = version_store.get_program_version(data)
            program_version = compute_new_version(current_program, fraction)
            version_store.set_program_version(data, program_version)

    saved = False
    if updated:
        saved = version_store.save_versions(data, versions_path)

    return {
        'updated': updated,
        'skipped': skipped,
        'saved': saved,
        'total_count': total_count,
        'program_version': program_version,
        }