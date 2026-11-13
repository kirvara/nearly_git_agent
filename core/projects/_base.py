# -*- coding: utf-8 -*-
"""Базовые константы и утилиты пакета projects."""# -*- coding: utf-8 -*-

import os

PROJECTS_FILENAME = "projects.json"
PROJECTS_DIRNAME = "projects"
PROJECTS_TRASH_FILENAME = "projects_trash.json"

# Шум, в который не спускаемся (на случай фолбэка «внутри корня NGA»).
_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", "venv", ".venv",
    "dist", "build", ".idea", ".vscode",
}


def _abs(path: str) -> str:
    """Абсолютный нормализованный путь."""
    return os.path.abspath(path)


def _has_git(abs_dir: str) -> bool:
    """Проверить наличие папки .git."""
    return os.path.exists(os.path.join(abs_dir, ".git"))
