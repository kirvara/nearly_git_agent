# -*- coding: utf-8 -*-
"""Ввод/вывод файла корзины projects_trash.json."""

import json
import os

from core.projects._base import PROJECTS_TRASH_FILENAME
from core.projects.model import TrashedProject
from core.projects.workspace import workspace_root


def trash_file_path(root: str) -> str:
    """Путь к projects_trash.json (рядом с projects.json)."""
    return os.path.join(workspace_root(root), PROJECTS_TRASH_FILENAME)


def load_trash(root: str) -> list[TrashedProject]:
    """Читает корзину. Отсутствующий/битый файл -> []."""
    path = trash_file_path(root)
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        return []
    items = raw.get("trashed") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    return [TrashedProject.from_dict(it) for it in items if isinstance(it, dict)]


def save_trash(root: str, items: list[TrashedProject]) -> None:
    """Атомарно пишет projects_trash.json."""
    path = trash_file_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        "version": 1,
        "trashed": [it.to_dict() for it in items],
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)