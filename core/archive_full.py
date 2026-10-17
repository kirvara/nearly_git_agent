# -*- coding: utf-8 -*-
"""Полный архив проекта NearlyGitAgent.

Новый модуль (2026-10-17). Отделён от delta-архива:
- delta архивирует только изменённые файлы (список ChangedFile),
  ротируется автоматикой;
- full архивирует ВСЁ дерево проекта (минус мусор),
  НЕ ротируется, создаётся вручную пользователем.

Общие примитивы (ArchiveReason, ArchiveResult, ManifestFile,
copy_to_cloud, MANIFEST_NAME) берём из core/archive.py,
чтобы не дублировать.

Формат: zip, full-YYYY-MM-DD_HHMMSS.zip.
manifest.json ВНУТРИ архива: reason, timestamp, files_count, files.

Исключения не бросаем: ОС-сбои → ArchiveResult(ok=False, error='os_error').
"""

from __future__ import annotations

import json
import os
import zipfile
from datetime import datetime
from pathlib import Path

from core.archive import (
    ARCHIVES_DIRNAME,
    MANIFEST_NAME,
    ArchiveReason,
    ArchiveResult,
    ManifestFile,
)


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

FULL_PREFIX = "full-"

# Что не тащим в полный архив: служебный мусор и сгенерированное.
# Сам archives/ исключаем всегда: иначе архивы архивируют сами себя.
EXCLUDE_DIRS = {
    ".git",
    "archives",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
    "venv",
    ".venv",
    "env",
    ".env",
    "node_modules",
}

EXCLUDE_FILES = {
    ".DS_Store",
    "Thumbs.db",
}


# ---------------------------------------------------------------------------
# Archiver (полный)
# ---------------------------------------------------------------------------

class FullArchiver:
    """Создаёт полный архив проекта. Синхронный.

    В GUI вызывается из фонового потока.
    """

    def __init__(self, project_root: str | os.PathLike) -> None:
        self.project_root = Path(project_root).resolve()
        self.archives_dir = self.project_root / ARCHIVES_DIRNAME

    # -- публичное ---------------------------------------------------------

    def create_full_archive(
        self,
        reason: ArchiveReason,
        now: datetime | None = None,
    ) -> ArchiveResult:
        """Создать zip со всем проектом (минус служебное).

        Ошибки ОС → ArchiveResult(ok=False, error='os_error').
        Исключений не бросает.
        """
        now = now or datetime.now()
        timestamp_compact = now.strftime("%Y-%m-%d_%H%M%S")
        timestamp_iso = now.strftime("%Y-%m-%dT%H:%M:%S")

        try:
            self.archives_dir.mkdir(parents=True, exist_ok=True)
            archive_path = (
                self.archives_dir / f"{FULL_PREFIX}{timestamp_compact}.zip"
            )

            manifest_files: list[ManifestFile] = []
            written = 0

            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for full_path in self._iter_project_files():
                    rel = full_path.relative_to(self.project_root).as_posix()
                    try:
                        size = full_path.stat().st_size
                        zf.write(full_path, arcname=rel)
                    except OSError:
                        # файл исчез между обходом и записью — пропускаем,
                        # но фиксируем в манифесте
                        manifest_files.append(ManifestFile(
                            path=rel, size=None, status=None,
                        ))
                        continue

                    manifest_files.append(ManifestFile(
                        path=rel, size=size, status=None,
                    ))
                    written += 1

                manifest = {
                    "reason": reason.value,
                    "timestamp": timestamp_iso,
                    "files_count": written,
                    "files": [
                        {
                            "path": m.path,
                            "size": m.size,
                            "status": m.status,
                        }
                        for m in manifest_files
                    ],
                }
                zf.writestr(
                    MANIFEST_NAME,
                    json.dumps(manifest, ensure_ascii=False, indent=2),
                )
        except OSError as exc:
            return ArchiveResult(
                ok=False,
                error='os_error',
                message=f'Не удалось создать полный архив: {exc}',
            )

        return ArchiveResult(ok=True, path=archive_path)

    # -- внутреннее --------------------------------------------------------

    def _iter_project_files(self):
        """Обойти дерево проекта, пропуская служебные папки и файлы.

        Генератор Path. Работает без рекурсии стека:
        os.walk корректно обрабатывает глубокие деревья.
        """
        for dirpath, dirnames, filenames in os.walk(self.project_root):
            # модифицируем dirnames на месте — os.walk учтёт исключения
            dirnames[:] = [
                d for d in dirnames
                if d not in EXCLUDE_DIRS
            ]

            for fname in filenames:
                if fname in EXCLUDE_FILES:
                    continue
                yield Path(dirpath) / fname