"""Архивация проекта NearlyGitAgent.

Синхронный модуль. Никаких потоков, никакого tkinter —
всё это в GUI. Здесь только логика:
- создание delta-архива изменённых файлов,
- скелет полного архива (на будущее),
- ротация старых delta-архивов,
- копирование архива в облако,
- единая точка should_archive() для трёх триггеров.

Ключевые решения:
- Архивы в <project_root>/archives/.
- Формат zip. Имя delta-YYYY-MM-DD_HHMMSS.zip — лексикографически
  совпадает с хронологическим порядком.
- Полные архивы full-*.zip не ротируются автоматически: их создаёт
  пользователь перед опасными правками, они ценнее дельта.
- manifest.json ВНУТРИ архива: причина, timestamp, файлы, git_status.
- should_archive(files, settings, now) — список файлов передаётся снаружи.
- prune_archives вызывается ПОСЛЕ успешного создания нового архива
  и удаляет только delta-*.zip.
- create_delta_archive НЕ бросает исключений: возвращает ArchiveResult.
  Ошибки ОС (диск, права, антивирус) попадают в error='os_error'.
"""

from __future__ import annotations

import json
import os
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

from core.files import ChangedFile, get_changed_files

# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

ARCHIVES_DIRNAME = "archives"
MANIFEST_NAME = "manifest.json"
DELTA_PREFIX = "delta-"


class ArchiveReason(str, Enum):
    """Причина архивации. Значение — то, что попадёт в manifest.json."""
    TIMER = "timer"                       # авто-таймер
    CLOSE = "close"                       # закрытие с архивацией
    MANUAL = "manual"                     # кнопка «Архив»
    CLOSE_NO_ARCHIVE = "close_no_archive" # закрыли без архивации


# ---------------------------------------------------------------------------
# Dataclass манифеста
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ManifestFile:
    """Запись о файле в манифесте."""
    path: str
    size: int | None      # None, если файл отсутствует (удалён)
    status: str | None = None   # git-статус, если известен ('M', 'D', '??', ...)


# ---------------------------------------------------------------------------
# Dataclass результата создания архива
# ---------------------------------------------------------------------------

@dataclass
class ArchiveResult:
    """Результат create_delta_archive().

    Несёт только факт: что произошло. Решение «записать в журнал»
    принимает вызывающий код.

    error — категория:
      - 'empty_files' — список файлов пуст, архивировать нечего;
      - 'os_error'    — сбой ОС при записи архива.
    """
    ok: bool
    path: Path | None = None
    error: str | None = None
    message: str | None = None
    files_count: int | None = None   # число файлов в архиве (при успехе)


# ---------------------------------------------------------------------------
# Dataclass результата копирования в облако
# ---------------------------------------------------------------------------

@dataclass
class CloudCopyResult:
    """Результат copy_to_cloud().

    Несёт только факт: что произошло. Решение «повторять или нет»
    принимает слой журнала.

    error — категория:
      - 'source_missing'   — архива нет по указанному пути;
      - 'cloud_dir_missing' — папки в облаке нет;
      - 'os_error'         — сбой ОС при копировании.
    """
    ok: bool
    path: Path | None = None
    error: str | None = None
    message: str | None = None


# ---------------------------------------------------------------------------
# Archiver
# ---------------------------------------------------------------------------

class Archiver:
    """Создаёт и ротирует архивы проекта.

    Синхронный. В GUI вызывается через ThreadPoolExecutor.
    """

    def __init__(self, project_root: str | os.PathLike) -> None:
        self.project_root = Path(project_root).resolve()
        self.archives_dir = self.project_root / ARCHIVES_DIRNAME

    # -- публичное ---------------------------------------------------------

    def create_delta_archive(
        self,
        files: list[ChangedFile],
        reason: ArchiveReason,
        now: datetime | None = None,
    ) -> ArchiveResult:
        """Создать zip-архив перечисленных файлов.

        files — список ChangedFile из get_changed_files().
        Пустой список → ArchiveResult(ok=False, error='empty_files').
        Отсутствующие на диске файлы пропускаются, но фиксируются
        в манифесте с size=None (например, удалённые).

        Ошибки ОС (диск, права, антивирус) → ArchiveResult(ok=False,
        error='os_error'). Исключений не бросает.
        """
        if not files:
            return ArchiveResult(
                ok=False,
                error='empty_files',
                message='Нечего архивировать: список файлов пуст',
            )

        now = now or datetime.now()
        timestamp_compact = now.strftime("%Y-%m-%d_%H%M%S")
        timestamp_iso = now.strftime("%Y-%m-%dT%H:%M:%S")

        try:
            self.archives_dir.mkdir(parents=True, exist_ok=True)
            archive_path = (
                self.archives_dir / f"{DELTA_PREFIX}{timestamp_compact}.zip"
            )

            manifest_files: list[ManifestFile] = []
            written = 0

            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for cf in files:
                    rel = cf.rel_path.replace("\\", "/")
                    full = self.project_root / rel
                    if full.is_file():
                        zf.write(full, arcname=rel)
                        manifest_files.append(ManifestFile(
                            path=rel,
                            size=full.stat().st_size,
                            status=cf.status,
                        ))
                        written += 1
                    else:
                        # файл удалён или недоступен — фиксируем в манифесте
                        manifest_files.append(ManifestFile(
                            path=rel,
                            size=None,
                            status=cf.status,
                        ))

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
                message=f'Не удалось создать архив: {exc}',
            )

        return ArchiveResult(ok=True, path=archive_path,
                             files_count=written)

    def create_full_archive(
        self,
        reason: ArchiveReason,
        now: datetime | None = None,
    ) -> Path:
        """Полный архив проекта. Скелет на будущее.

        Пока не реализован: полный архив требует обхода всего дерева,
        это отдельная задача (см. бэклог). Сигнатура зафиксирована,
        чтобы вызывающий код мог писаться заранее.
        """
        raise NotImplementedError(
            "create_full_archive: полный архив пока не реализован"
        )

    def prune_archives(self, keep_count: int) -> int:
        """Удалить старые delta-архивы, оставить keep_count самых новых.

        Ротируются ТОЛЬКО delta-*.zip. Полные архивы full-*.zip
        не трогаются: их создаёт пользователь перед опасными правками,
        они ценнее дельта и не должны смываться автоматикой.

        Сортировка по имени (delta-YYYY-MM-DD_HHMMSS.zip сортируется
        лексикографически = хронологически). Fallback на mtime,
        если имя не по шаблону.
        Возвращает количество удалённых файлов.
        """
        if keep_count < 0:
            raise ValueError("keep_count не может быть отрицательным")

        if not self.archives_dir.is_dir():
            return 0

        archives = [
            p for p in self.archives_dir.glob(f"{DELTA_PREFIX}*.zip")
            if p.is_file()
        ]
        if len(archives) <= keep_count:
            return 0

        archives.sort(key=self._archive_sort_key)
        to_delete = archives[: len(archives) - keep_count]

        removed = 0
        for path in to_delete:
            try:
                path.unlink()
                removed += 1
            except OSError:
                # не роняем всю ротацию из-за одного файла
                continue
        return removed

    def list_archives(self) -> list[Path]:
        """Все архивы, отсортированные от новых к старым."""
        if not self.archives_dir.is_dir():
            return []
        archives = [p for p in self.archives_dir.glob("*.zip") if p.is_file()]
        archives.sort(key=self._archive_sort_key, reverse=True)
        return archives

    # -- внутреннее --------------------------------------------------------

    @staticmethod
    def _archive_sort_key(path: Path) -> tuple[str, float]:
        """Ключ сортировки: (имя, mtime). Имя — основной критерий."""
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        return (path.name, mtime)


# ---------------------------------------------------------------------------
# Копирование архива в облако
# ---------------------------------------------------------------------------

def copy_to_cloud(
    archive_path: str | os.PathLike,
    cloud_dir: str | os.PathLike,
) -> CloudCopyResult:
    """Скопировать архив в облачную папку.

    Возвращает CloudCopyResult с фактом: ok / путь / категория ошибки /
    человекочитаемое сообщение. Решение «повторять или нет» принимает
    слой журнала.

    Поведение:
    - файла нет  → error='source_missing';
    - папки нет  → error='cloud_dir_missing';
    - сбой ОС    → error='os_error';
    - успех      → ok=True, path = куда скопировано.

    Перезапись существующего файла в облаке — без вопросов
    (shutil.copy2 перезаписывает молча).
    """
    src = Path(archive_path)
    dst_dir = Path(cloud_dir)

    if not src.is_file():
        return CloudCopyResult(
            ok=False,
            error='source_missing',
            message=f'Архив не найден: {src}',
        )

    if not dst_dir.is_dir():
        return CloudCopyResult(
            ok=False,
            error='cloud_dir_missing',
            message=f'Папка облака не найдена: {dst_dir}',
        )

    dst = dst_dir / src.name
    try:
        shutil.copy2(src, dst)
    except OSError as exc:
        return CloudCopyResult(
            ok=False,
            error='os_error',
            message=f'Не удалось скопировать архив: {exc}',
        )

    return CloudCopyResult(ok=True, path=dst)


# ---------------------------------------------------------------------------
# should_archive — единая точка для трёх триггеров
# ---------------------------------------------------------------------------

def should_archive(
    files: list[ChangedFile] | None,
    settings: dict,
    now: datetime | None = None,
) -> ArchiveReason | None:
    """Пора ли архивировать? Возвращает причину или None.

    Файлы передаются снаружи (обычно результат get_changed_files).
    Это позволяет:
    - не дёргать git внутри should_archive,
    - легко тестировать без реального репозитория,
    - GUI делает get_changed_files ОДИН раз на тик.

    files is None — значит get_changed_files не смог (не git).
    files == []  — репозиторий есть, изменений нет.

    Логика (для триггера TIMER):
    - archive_enabled должен быть True,
    - files непустой,
    - прошло >= archive_interval_minutes с last_archive_time
      (0 в last_archive_time = «никогда», срабатывает сразу).

    Для CLOSE и MANUAL should_archive не используется:
    - MANUAL — всегда архивирует, без проверок;
    - CLOSE — решает GUI по archive_on_close / archive_on_close_ask.
    """
    if files is None or not files:
        return None

    if not settings.get("archive_enabled", False):
        return None

    interval_min = int(settings.get("archive_interval_minutes", 60) or 60)
    last_ts = settings.get("last_archive_time", 0) or 0

    now = now or datetime.now()
    now_ts = now.timestamp()

    # last_archive_time == 0 → «никогда» → архивируем сразу
    if last_ts > 0 and (now_ts - last_ts) < interval_min * 60:
        return None

    return ArchiveReason.TIMER


# ---------------------------------------------------------------------------
# helpers для GUI
# ---------------------------------------------------------------------------

def collect_changed_files(project_root: str | os.PathLike) -> list[ChangedFile] | None:
    """Обёртка над get_changed_files. Оставлена для симметрии API.

    GUI может вызывать либо эту функцию, либо напрямую core.files.get_changed_files.
    """
    return get_changed_files(project_root)
