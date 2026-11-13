# -*- coding: utf-8 -*-
"""Определение путей workspace и контейнера проектов."""

import os

from core.projects._base import _abs, PROJECTS_DIRNAME, PROJECTS_FILENAME


def projects_dir(root: str) -> str:
    """Каталог, в котором лежат папки проектов."""
    abs_root = _abs(root)
    # Ожидаемо: <workspace>/projects/<project>  -> контейнер = <workspace>/projects
    parent = os.path.dirname(abs_root)
    if os.path.basename(parent).lower() == PROJECTS_DIRNAME:
        return parent
    # Фолбэк: <root>/projects
    candidate = os.path.join(abs_root, PROJECTS_DIRNAME)
    if os.path.isdir(candidate):
        return candidate
    return abs_root


def workspace_root(root: str) -> str:
    """Корень рабочего пространства (где живёт projects.json)."""
    pdir = projects_dir(root)
    if _abs(pdir) == _abs(root):
        return _abs(root)  # фолбэк: реестр в самом корне NGA
    return os.path.dirname(pdir)


def projects_file_path(root: str) -> str:
    """Путь к файлу реестра projects.json."""
    return os.path.join(workspace_root(root), PROJECTS_FILENAME)
