# -*- coding: utf-8 -*-
"""Пакет управления реестром проектов NGA.

Публичный API пакета.
"""

from core.projects._base import (
    _SKIP_DIRS,
    PROJECTS_DIRNAME,
    PROJECTS_FILENAME,
    PROJECTS_TRASH_FILENAME,
    _abs,
    _has_git,
)
from core.projects.archive import (
    archive_registry,
)
from core.projects.model import (
    Project,
    ProjectsFile,
    TrashedProject,
)
from core.projects.registry import (
    ProjectNoGitError,
    add,
    find,
    load,
    merge,
    remove,
    save,
)
from core.projects.scan import (
    ensure_git_dir,
    scan,
)
from core.projects.trash import (
    purge_missing_folders,
    purge_trashed,
    restore_project,
    trash_project,
)
from core.projects.trash_io import (
    load_trash,
    save_trash,
    trash_file_path,
)
from core.projects.workspace import (
    projects_dir,
    projects_file_path,
    workspace_root,
)

__all__ = [
    'PROJECTS_FILENAME',
    'PROJECTS_DIRNAME',
    'PROJECTS_TRASH_FILENAME',
    '_SKIP_DIRS',
    '_abs',
    '_has_git',
    'projects_dir',
    'workspace_root',
    'projects_file_path',
    'Project',
    'ProjectsFile',
    'TrashedProject',
    'archive_registry',
    'ensure_git_dir',
    'scan',
    'ProjectNoGitError',
    'load',
    'save',
    'merge',
    'find',
    'add',
    'remove',
    'trash_file_path',
    'load_trash',
    'save_trash',
    'trash_project',
    'restore_project',
    'purge_trashed',
    'purge_missing_folders',
]