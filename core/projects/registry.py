# -*- coding: utf-8 -*-
"""Чтение, сохранение и управление реестром projects.json."""

import json
import os
from typing import Iterable

from core.projects._base import _abs, _has_git
from core.projects.archive import archive_registry
from core.projects.model import Project, ProjectsFile

# Импорт из legacy временный: load_trash переедет в trash_io на шаге 6
from core.projects.trash_io import load_trash
from core.projects.workspace import projects_file_path, workspace_root


class ProjectNoGitError(ValueError):
    """В каталоге проекта нет .git."""


def _root_rel_path(root: str) -> str:
    """Относительный путь корня NGA от workspace_root (для is_root)."""
    base = workspace_root(root)
    return os.path.relpath(_abs(root), base).replace("\\", "/")


def _root_project(root: str) -> Project:
    return Project(
        name=os.path.basename(_abs(root)) or "root",
        path=_root_rel_path(root),
        is_root=True,
    )


def load(root: str) -> ProjectsFile:
    """Читает projects.json. Битый/отсутствующий -> дефолт с одним корнем."""
    path = projects_file_path(root)
    default = ProjectsFile(projects=[_root_project(root)])
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        return default

    items = raw.get("projects") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return default

    projects: list[Project] = []
    seen_root = False
    for item in items:
        if not isinstance(item, dict):
            continue
        proj = Project.from_dict(item)
        if proj.is_root:
            if seen_root:
                continue
            seen_root = True
        projects.append(proj)

    if not seen_root:
        projects.insert(0, _root_project(root))
    return ProjectsFile(projects=projects, version=int(raw.get("version", 1)))


def _normalize_path(root: str, path: str) -> str:
    """Абсолютный путь -> относительный от workspace_root (с '/')."""
    if not path:
        return ""
    base = workspace_root(root)
    abs_path = os.path.normpath(os.path.join(base, path))
    rel = os.path.relpath(abs_path, base)
    return rel.replace("\\", "/")


def save(root: str, data: ProjectsFile) -> None:
    """Атомарно пишет projects.json в workspace_root."""
    for proj in data.projects:
        proj.path = _normalize_path(root, proj.path)

    path = projects_file_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data.to_dict(), fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def merge(root: str, existing: ProjectsFile,
          scanned: Iterable[Project] | None = None) -> ProjectsFile:
    """Добавляет найденные проекты, не затирая ручные записи.

    Проекты, которые сейчас находятся в корзине, при сканировании
    игнорируются (не возвращаются в активный список).
    """
    # Импортируем scan здесь, чтобы избежать циклического импорта
    from core.projects.scan import scan
    
    if scanned is None:
        scanned = scan(root)

    # Загружаем корзину, чтобы исключить эти проекты из автоскана
    trash = load_trash(root)
    trashed_names = {it.project.name for it in trash}
    trashed_paths = {it.project.path for it in trash}

    by_abs: dict[str, Project] = {}
    for proj in existing.projects:
        by_abs[os.path.normpath(proj.abs_path(root))] = proj

    result = list(existing.projects)
    for proj in scanned:
        # Пропускаем, если он в корзине
        if proj.name in trashed_names or proj.path in trashed_paths:
            continue

        key = os.path.normpath(proj.abs_path(root))
        if key in by_abs:
            continue
        by_abs[key] = proj
        result.append(proj)

    if not any(p.is_root for p in result):
        result.insert(0, _root_project(root))
    return ProjectsFile(projects=result, version=existing.version)


def find(data: ProjectsFile, name_or_path: str) -> Project | None:
    for proj in data.projects:
        if proj.name == name_or_path or proj.path == name_or_path:
            return proj
    return None


def add(root: str, data: ProjectsFile, name: str, path: str) -> Project:
    """Добавляет проект вручную. ValueError на дубль/несуществующий/без .git."""
    if not path:
        raise ValueError("Пустой путь проекта")
    base = workspace_root(root)
    abs_path = os.path.normpath(os.path.join(base, path))
    if not os.path.isdir(abs_path):
        raise ValueError(f"Каталог не существует: {abs_path}")
    if not _has_git(abs_path):
        raise ProjectNoGitError(f"В каталоге нет .git: {abs_path}")
    for proj in data.projects:
        if os.path.normpath(proj.abs_path(root)) == abs_path:
            raise ValueError(f"Проект уже в реестре: {proj.name}")
    rel = _normalize_path(root, abs_path)
    proj = Project(name=name or os.path.basename(abs_path),
                   path=rel, is_root=False)

    # Страховочный архив текущего registry (до добавления).
    # Симметрично trash_project(): архив фиксирует предыдущее состояние.
    archive_registry(root)

    data.projects.append(proj)
    return proj


def remove(data: ProjectsFile, name_or_path: str) -> bool:
    """Удаляет проект по имени/пути. Корень удалить нельзя."""
    proj = find(data, name_or_path)
    if proj is None or proj.is_root:
        return False
    data.projects.remove(proj)
    return True