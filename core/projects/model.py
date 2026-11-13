
# -*- coding: utf-8 -*-
"""Модели данных реестра проектов (Project, ProjectsFile, TrashedProject)."""

import os
from dataclasses import dataclass, field

from core.projects.workspace import workspace_root


@dataclass
class Project:
    """Один репозиторий в реестре."""

    name: str
    path: str  # относительно workspace_root; "projects/<name>"
    is_root: bool = False

    def abs_path(self, root: str) -> str:
        """Абсолютный путь проекта для данного корня NGA."""
        base = workspace_root(root)
        return os.path.normpath(os.path.join(base, self.path))

    def to_dict(self) -> dict:
        return {"name": self.name, "path": self.path, "is_root": self.is_root}

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        return cls(
            name=str(data.get("name") or ""),
            path=str(data.get("path") or ""),
            is_root=bool(data.get("is_root", False)),
        )


@dataclass
class ProjectsFile:
    """Модель файла projects.json."""

    projects: list[Project] = field(default_factory=list)
    version: int = 1

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "projects": [p.to_dict() for p in self.projects],
        }


@dataclass
class TrashedProject:
    """Запись в корзине: проект + метаданные удаления."""

    project: Project
    trashed_at: str
    original_abs_path: str

    def to_dict(self) -> dict:
        d = self.project.to_dict()
        d["trashed_at"] = self.trashed_at
        d["original_abs_path"] = self.original_abs_path
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "TrashedProject":
        return cls(
            project=Project.from_dict(data),
            trashed_at=str(data.get("trashed_at") or ""),
            original_abs_path=str(data.get("original_abs_path") or ""),
        )