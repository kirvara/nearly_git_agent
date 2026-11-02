"""Реестр проектов (workspace) NGA.

Реестр — общий для всего рабочего пространства, лежит в корне workspace
(например, ``ai_workspace/projects.json``), а не в каждом проекте.

Раскладка:
    ai_workspace/
        projects.json              <- реестр (создаётся при save)
        projects/
            nearly_git_agent/      <- is_root: true (NGA запущен отсюда)
            home_accounting/       <- is_root: false
            ...

Проект — любая папка в ``projects/`` с ``.git``. Имя проекта = имя папки.
Внутрь проекта скан не спускается (vault/, core/, ui/ не трогаются).

Если структура иная (NGA запущен не из ``projects/<name>/``), используется
фолбэк: workspace_root = родитель корня NGA, projects_dir = <workspace>/projects;
если и его нет — скан идёт внутри корня NGA (старое поведение).
"""

from __future__ import annotations

import json
import os
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable

PROJECTS_FILENAME = "projects.json"
PROJECTS_DIRNAME = "projects"

# Шум, в который не спускаемся (на случай фолбэка «внутри корня NGA»).
_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", "venv", ".venv",
    "dist", "build", ".idea", ".vscode",
}


# ---------------------------------------------------------------------------
# Определение workspace / контейнера проектов
# ---------------------------------------------------------------------------

def _abs(path: str) -> str:
    return os.path.abspath(path)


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
    return os.path.join(workspace_root(root), PROJECTS_FILENAME)


# ---------------------------------------------------------------------------
# Модель
# ---------------------------------------------------------------------------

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
    projects: list[Project] = field(default_factory=list)
    version: int = 1

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "projects": [p.to_dict() for p in self.projects],
        }


# ---------------------------------------------------------------------------
# load / save
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Архивация реестра
# ---------------------------------------------------------------------------

def archive_registry(root: str) -> bool:
    """Создать zip-архив текущего projects.json в workspace/archives/.

    Вызывать после save(), когда реестр содержательно изменился.
    Возвращает True при успехе, False при ошибке.
    """
    path = projects_file_path(root)
    if not os.path.isfile(path):
        return False

    ws = workspace_root(root)
    archives_dir = os.path.join(ws, "archives")

    try:
        os.makedirs(archives_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        zip_path = os.path.join(archives_dir, f"delta-projects-{ts}.zip")

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # Добавляем сам projects.json
            zf.write(path, arcname=PROJECTS_FILENAME)

            # Добавляем простой манифест
            manifest = {
                "reason": "manual",
                "timestamp": ts,
                "files": [PROJECTS_FILENAME]
            }
            zf.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2)
            )

        print(f"[projects] Архив реестра создан: {zip_path}")
        return True
    except Exception as e:
        print(f"[projects] ОШИБКА архивации реестра: {e}")
        return False


# ---------------------------------------------------------------------------
# Автоскан
# ---------------------------------------------------------------------------

def _has_git(abs_dir: str) -> bool:
    return os.path.exists(os.path.join(abs_dir, ".git"))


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


# ---------------------------------------------------------------------------
# Слияние / ручное управление
# ---------------------------------------------------------------------------

def merge(root: str, existing: ProjectsFile,
          scanned: Iterable[Project] | None = None) -> ProjectsFile:
    """Добавляет найденные проекты, не затирая ручные записи."""
    if scanned is None:
        scanned = scan(root)

    by_abs: dict[str, Project] = {}
    for proj in existing.projects:
        by_abs[os.path.normpath(proj.abs_path(root))] = proj

    result = list(existing.projects)
    for proj in scanned:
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
        raise ValueError(f"В каталоге нет .git: {abs_path}")
    for proj in data.projects:
        if os.path.normpath(proj.abs_path(root)) == abs_path:
            raise ValueError(f"Проект уже в реестре: {proj.name}")
    rel = _normalize_path(root, abs_path)
    proj = Project(name=name or os.path.basename(abs_path),
                   path=rel, is_root=False)
    data.projects.append(proj)
    return proj


def remove(data: ProjectsFile, name_or_path: str) -> bool:
    """Удаляет проект по имени/пути. Корень удалить нельзя."""
    proj = find(data, name_or_path)
    if proj is None or proj.is_root:
        return False
    data.projects.remove(proj)
    return True