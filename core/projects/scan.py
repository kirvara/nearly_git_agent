# -*- coding: utf-8 -*-
"""Автоскан папок с .git и создание маркерных .git."""

import os

from core.projects._base import _SKIP_DIRS, _abs, _has_git
from core.projects.model import Project
from core.projects.workspace import projects_dir, workspace_root


def ensure_git_dir(abs_path: str) -> bool:
    """Создать пустую папку .git, если её нет.

    NGA использует .git как маркер проекта, а не как настоящий
    репозиторий. Возвращает True, если .git существует/создана.
    """
    git_dir = os.path.join(abs_path, ".git")
    if os.path.exists(git_dir):
        return True
    try:
        os.makedirs(git_dir, exist_ok=False)
        return True
    except OSError:
        return False


def scan(root: str) -> list[Project]:
    """Сканирует контейнер проектов: папки с .git -> Project (is_root: false)."""
    abs_root = _abs(root)
    pdir = _abs(projects_dir(root))

    found: list[Project] = []
    try:
        entries = sorted(os.listdir(pdir))
    except OSError:
        return found

    for entry in entries:
        if entry in _SKIP_DIRS:
            continue
        child = os.path.join(pdir, entry)
        if not os.path.isdir(child) or not _has_git(child):
            continue
        if _abs(child) == abs_root:
            continue  # корень NGA добавляется отдельно как is_root
        rel = os.path.relpath(child, workspace_root(root)).replace("\\", "/")
        found.append(Project(name=entry, path=rel, is_root=False))

    return found