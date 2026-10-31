"""Работа с файловой системой проекта.

Фундамент для архивации и вкладки «Файлы».
Только stdlib, не зависит от tkinter.

Ключевые решения:
- os.scandir + ленивая загрузка (UI не зависает на больших папках).
- Кэш list_dir по mtime директории (OrderedDict, maxsize=256).
- Безопасный обход: PermissionError / OSError не роняют агента.
- Относительные пути от project_root — везде, где можно.
- is_ignored_dir (точное имя) и is_ignored_path (glob по сегментам) — разные функции.
- get_changed_files через `git status --porcelain`; None, если не git-репозиторий.
- show_hidden управляет фильтрацией служебного: .git скрыт всегда,
  остальное (IGNORED_DIRS / IGNORED_PATTERNS) — только при show_hidden=False.
"""

from __future__ import annotations

import fnmatch
import os
import subprocess
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

# Папки, которые не показываем в дереве и не архивируем.
# Сравнение — по точному имени сегмента пути.
IGNORED_DIRS: frozenset[str] = frozenset({
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".idea",
    ".vscode",
    "node_modules",
    "archives",
    "backups",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "vault",
    ".aider.tags.cache.v4",
})

# Файлы, которые не показываем и не архивируем.
# Сравнение — fnmatch по имени файла.
IGNORED_PATTERNS: tuple[str, ...] = (
    "*.pyc",
    "*.pyo",
    "*.pyd",
    "*.log",
    ".coverage",
    "*.tmp",
    "*.bak",
    "Thumbs.db",
    ".DS_Store",
    "nga.lock",
    "settings.json",
    ".nga_versions.json",
    ".aider.*",
)

# Папка, которую скрываем всегда, даже при show_hidden=True.
# .git в дереве — тысячи объектов и риск случайно тронуть.
ALWAYS_HIDDEN_DIRS: frozenset[str] = frozenset({".git"})

_CACHE_MAXSIZE = 256


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DirEntry:
    """Одна запись в директории (файл или папка)."""
    name: str
    rel_path: str          # относительно project_root, через '/'
    is_dir: bool
    size: int              # 0 для папок
    mtime: float


@dataclass(frozen=True)
class ChangedFile:
    """Запись из `git status --porcelain`."""
    status: str            # 'M', 'A', '??', 'D', 'R', ... (как отдаёт git)
    rel_path: str          # относительно project_root, через '/'


# ---------------------------------------------------------------------------
# Игноры
# ---------------------------------------------------------------------------

def is_ignored_dir(name: str) -> bool:
    """Папка с таким именем игнорируется? Сравнение точное."""
    return name in IGNORED_DIRS


def is_ignored_path(rel_path: str) -> bool:
    """Путь (относительный, через '/') игнорируется?

    Проверяет каждый сегмент пути на IGNORED_DIRS
    и последний сегмент (имя файла) на IGNORED_PATTERNS.
    """
    if not rel_path:
        return False
    parts = rel_path.replace("\\", "/").split("/")
    for part in parts[:-1]:
        if part in IGNORED_DIRS:
            return True
    name = parts[-1]
    if name in IGNORED_DIRS:
        return True
    for pattern in IGNORED_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            return True
    return False


# ---------------------------------------------------------------------------
# FileSystemExplorer
# ---------------------------------------------------------------------------

class FileSystemExplorer:
    """Навигация по проекту с кэшем list_dir.

    Кэш инвалидируется по mtime директории. На NTFS mtime папки
    не меняется при изменении содержимого файла внутри — но для
    навигации этого достаточно: нам важно знать, изменился ли
    *состав* записей, а не содержимое файлов.

    show_hidden:
    - False (по умолчанию) — служебное (IGNORED_DIRS / IGNORED_PATTERNS)
      скрыто, .git скрыт всегда;
    - True — служебное показывается, .git всё равно скрыт.
    """

    def __init__(self, project_root: str | os.PathLike,
                 show_hidden: bool = False) -> None:
        self.root = Path(project_root).resolve()
        self._show_hidden = bool(show_hidden)
        # rel_path -> (dir_mtime, entries)
        self._cache: OrderedDict[str, tuple[float, list[DirEntry]]] = OrderedDict()

    # -- публичное ---------------------------------------------------------

    def set_show_hidden(self, value: bool) -> None:
        """Включить/выключить показ служебного. Сбрасывает кэш."""
        value = bool(value)
        if value != self._show_hidden:
            self._show_hidden = value
            self.invalidate()

    @property
    def show_hidden(self) -> bool:
        return self._show_hidden

    def list_dir(self, rel_path: str = "") -> list[DirEntry]:
        """Записи директории. Без рекурсии. Пустой список, если недоступна."""
        rel_path = _normalize_rel(rel_path)
        full = self.root / rel_path if rel_path else self.root

        try:
            dir_stat = full.stat()
        except (PermissionError, OSError):
            return []

        if not full.is_dir():
            return []

        cached = self._cache.get(rel_path)
        if cached is not None and cached[0] == dir_stat.st_mtime:
            self._cache.move_to_end(rel_path)
            return list(cached[1])

        entries = self._scan(full, rel_path)
        self._cache[rel_path] = (dir_stat.st_mtime, entries)
        self._cache.move_to_end(rel_path)
        while len(self._cache) > _CACHE_MAXSIZE:
            self._cache.popitem(last=False)
        return list(entries)

    def invalidate(self, rel_path: str | None = None) -> None:
        """Сбросить кэш для пути или целиком."""
        if rel_path is None:
            self._cache.clear()
        else:
            self._cache.pop(_normalize_rel(rel_path), None)

    # -- внутреннее --------------------------------------------------------

    def _scan(self, full_dir: Path, rel_dir: str) -> list[DirEntry]:
        entries: list[DirEntry] = []
        try:
            with os.scandir(full_dir) as it:
                for entry in it:
                    name = entry.name
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                    except OSError:
                        continue

                    # .git скрыт всегда, независимо от show_hidden.
                    if is_dir and name in ALWAYS_HIDDEN_DIRS:
                        continue

                    # Служебное фильтруется только при show_hidden=False.
                    if not self._show_hidden:
                        if is_dir and is_ignored_dir(name):
                            continue
                        if not is_dir and is_ignored_path(
                            _join_rel(rel_dir, name)
                        ):
                            continue

                    try:
                        st = entry.stat(follow_symlinks=False)
                    except (PermissionError, OSError):
                        continue
                    entries.append(DirEntry(
                        name=name,
                        rel_path=_join_rel(rel_dir, name),
                        is_dir=is_dir,
                        size=0 if is_dir else st.st_size,
                        mtime=st.st_mtime,
                    ))
        except (PermissionError, OSError):
            return []

        entries.sort(key=lambda e: (not e.is_dir, e.name.casefold()))
        return entries


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def get_changed_files(project_root: str | os.PathLike) -> list[ChangedFile] | None:
    """Изменённые файлы по `git status --porcelain`.

    Возвращает None, если project_root не git-репозиторий или git недоступен.
    Пустой список — если репозиторий есть, но изменений нет.
    """
    root = Path(project_root).resolve()
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (FileNotFoundError, OSError):
        return None

    if result.returncode != 0:
        return None

    changed: list[ChangedFile] = []
    for line in result.stdout.splitlines():
        if len(line) < 4:
            continue
        # Формат: XY<space>path  или  XY<space>old -> new
        status = line[:2].strip() or "?"
        path = line[3:]
        if " -> " in path:
            # переименование: берём новое имя
            path = path.split(" -> ", 1)[1]
        path = path.strip().strip('"').replace("\\", "/")
        if not path:
            continue
        if is_ignored_path(path):
            continue
        changed.append(ChangedFile(status=status, rel_path=path))
    return changed


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _normalize_rel(rel_path: str) -> str:
    if not rel_path:
        return ""
    return rel_path.replace("\\", "/").strip("/")


def _join_rel(rel_dir: str, name: str) -> str:
    if not rel_dir:
        return name
    return f"{rel_dir}/{name}"


# ---------------------------------------------------------------------------
# vault
# ---------------------------------------------------------------------------

def get_vault_files(project_root: str | os.PathLike) -> list[ChangedFile]:
    """Найти все файлы в vault/ (без учета git)."""
    root = Path(project_root).resolve()
    vault_dir = root / "vault"
    if not vault_dir.is_dir():
        return []

    changed = []
    for dirpath, _, filenames in os.walk(vault_dir):
        for filename in filenames:
            full_path = Path(dirpath) / filename
            try:
                rel_path = full_path.relative_to(root).as_posix()
            except ValueError:
                continue
            changed.append(ChangedFile(status="V", rel_path=rel_path))
    return changed