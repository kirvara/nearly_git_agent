"""Оркестрация архивации: диск → облако → журнал.

Высокоуровневая операция. Связывает три модуля:
- core.archive — создание архива, копирование в облако, ротация;
- core.journal — запись неудач и закрытие их успехом;
- core.settings — читает cloud_enabled, cloud_dir, journal_max_entries.

Приоритет:
- Сначала архив на диск. Если упал — облако не трогаем, пишем в журнал.
- Если диск ок, но облако упало — пишем в журнал, но архив на диске цел.
- Если оба ок — закрываем предыдущие неудачи через mark_resolved.

Что НЕ делает этот модуль:
- не показывает диалогов (это GUI);
- не читает журнал для показа пользователю (это GUI);
- не обновляет last_archive_time в настройках (это вызывающий код).

Поле stage в результате говорит GUI, где остановились:
- 'empty'  — нечего архивировать;
- 'syntax' — барьер синтаксиса не пройден (issues заполнены);
- 'pc'     — упал шаг создания архива;
- 'cloud'  — упал шаг копирования в облако;
- 'done'   — всё прошло успешно.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.archive import (
    Archiver,
    ArchiveReason,
    copy_to_cloud,
)
from core.archive_full import FullArchiver
from core.files import ChangedFile
from core.journal import JournalEntry, append_failure, mark_resolved
from core.logger import append_event

# ---------------------------------------------------------------------------
# Результат
# ---------------------------------------------------------------------------

@dataclass
class ArchiveFlowResult:
    """Результат run_archive_flow()."""
    ok: bool
    stage: str = 'done'      # 'empty' | 'syntax' | 'pc' | 'cloud' | 'done'
    archive_path: Path | None = None
    cloud_path: Path | None = None
    pc_error: str | None = None
    pc_message: str | None = None
    cloud_attempted: bool = False
    cloud_error: str | None = None
    cloud_message: str | None = None
    pruned: int = 0
    journaled: bool = False
    resolved_count: int = 0
    issues: list | None = None   # list[SyntaxIssue] при stage='syntax'


# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def run_archive_flow(
    project_root: str | os.PathLike,
    files: list[ChangedFile] | None,
    reason: ArchiveReason,
    settings: dict,
    now: datetime | None = None,
) -> ArchiveFlowResult:
    """Создать архив, скопировать в облако, обновить журнал.

    Параметры:
    - project_root: корень проекта;
    - files: список ChangedFile или None;
    - reason: причина архивации;
    - settings: словарь настроек;
    - now: момент времени (для тестов), по умолчанию — datetime.now().

    Возвращает ArchiveFlowResult. Исключений не бросает.
    """
    now = now or datetime.now()
    now_iso = now.strftime('%Y-%m-%dT%H:%M:%S')

    # Шаг 1: есть ли что архивировать
    if files is None or not files:
        if reason is ArchiveReason.MANUAL:
            _log_archive_run(
                project_root, reason, stage='empty',
                error='empty_files', result='fail',
            )
        return ArchiveFlowResult(
            ok=False,
            stage='empty',
            pc_error='empty_files',
            pc_message='Нечего архивировать: изменений нет',
        )

    # Шаг 2: создать архив на диск
    archiver = Archiver(project_root)
    archive_result = archiver.create_delta_archive(files, reason, now=now)

    if not archive_result.ok:
        _journal_pc_failure(
            project_root, files, reason, settings, now_iso,
            archive_result.error, archive_result.message,
        )
        _log_archive_run(
            project_root, reason, stage='delta',
            error=archive_result.error, result='fail',
        )
        return ArchiveFlowResult(
            ok=False,
            stage='pc',
            pc_error=archive_result.error,
            pc_message=archive_result.message,
            journaled=True,
        )

    archive_path = archive_result.path

    # Шаг 3: облако (если включено)
    cloud_enabled = bool(settings.get('cloud_enabled', False))
    cloud_path: Path | None = None
    cloud_error: str | None = None
    cloud_message: str | None = None

    if cloud_enabled:
        cloud_dir = settings.get('cloud_dir', '')
        if not cloud_dir:
            cloud_error = 'cloud_dir_missing'
            cloud_message = 'Папка облака не задана в настройках'
        else:
            copy_result = copy_to_cloud(archive_path, cloud_dir)
            if not copy_result.ok:
                cloud_error = copy_result.error
                cloud_message = copy_result.message

        if cloud_error is not None:
            _journal_cloud_failure(
                project_root, files, reason, settings, now_iso,
                archive_path, cloud_error, cloud_message,
            )
            _log_archive_run(
                project_root, reason, stage='delta',
                files_count=archive_result.files_count,
                cloud_attempted=True, cloud_ok=False,
                cloud_error=cloud_error,
            )
            return ArchiveFlowResult(
                ok=False,
                stage='cloud',
                archive_path=archive_path,
                cloud_attempted=True,
                cloud_error=cloud_error,
                cloud_message=cloud_message,
                journaled=True,
            )

        cloud_path = copy_result.path

    # Шаг 4: ротация дельта-архивов
    pruned = 0
    if settings.get('archive_prune_enabled', False):
        keep = int(settings.get('archive_prune_keep', 20) or 0)
        pruned = archiver.prune_archives(keep)

    # Шаг 5: успех — закрыть предыдущие неудачи
    resolved_count = mark_resolved(project_root, now_iso)

    _log_archive_run(
        project_root, reason, stage='delta',
        files_count=archive_result.files_count,
        cloud_attempted=cloud_enabled,
        cloud_ok=True if cloud_enabled else None,
    )

    return ArchiveFlowResult(
        ok=True,
        stage='done',
        archive_path=archive_path,
        cloud_path=cloud_path,
        cloud_attempted=cloud_enabled,
        pruned=pruned,
        resolved_count=resolved_count,
    )


# ---------------------------------------------------------------------------
# Внутреннее: запись неудач в журнал
# ---------------------------------------------------------------------------

def _files_to_journal(files: list[ChangedFile]) -> list[dict]:
    """Сериализовать список файлов для журнала."""
    return [
        {'rel_path': cf.rel_path, 'status': cf.status}
        for cf in files
    ]


def _journal_max_entries(settings: dict) -> int:
    """Взять лимит записей из настроек."""
    try:
        return int(settings.get('journal_max_entries', 20))
    except (TypeError, ValueError):
        return 20


def _journal_pc_failure(
    project_root,
    files: list[ChangedFile],
    reason: ArchiveReason,
    settings: dict,
    now_iso: str,
    pc_error: str | None,
    pc_message: str | None,
) -> None:
    """Записать в журнал неудачу на этапе создания архива."""
    entry = JournalEntry(
        started_at=now_iso,
        reason=reason.value,
        files=_files_to_journal(files),
        pc_ok=False,
        pc_error=pc_error,
        pc_message=pc_message,
        cloud_attempted=False,
        cloud_ok=None,
        completed=False,
        resolved=False,
    )
    append_failure(project_root, entry, _journal_max_entries(settings))


def _journal_cloud_failure(
    project_root,
    files: list[ChangedFile],
    reason: ArchiveReason,
    settings: dict,
    now_iso: str,
    archive_path: Path,
    cloud_error: str | None,
    cloud_message: str | None,
) -> None:
    """Записать в журнал неудачу на этапе копирования в облако."""
    entry = JournalEntry(
        started_at=now_iso,
        reason=reason.value,
        files=_files_to_journal(files),
        pc_ok=True,
        pc_error=None,
        pc_message=f'Архив создан: {archive_path.name}',
        cloud_attempted=True,
        cloud_ok=False,
        cloud_error=cloud_error,
        cloud_message=cloud_message,
        completed=False,
        resolved=False,
    )
    append_failure(project_root, entry, _journal_max_entries(settings))


def _log_archive_run(
    project_root: str | os.PathLike,
    reason: ArchiveReason,
    stage: str,
    files_count: int | None = None,
    error: str | None = None,
    cloud_attempted: bool = False,
    cloud_ok: bool | None = None,
    cloud_error: str | None = None,
    severity: str = 'info',
    result: str = 'ok',
) -> None:
    """Записать событие archive_run в сессионный журнал.

    Ошибка записи в журнал не влияет на итог архивации.
    """
    detail: dict = {
        'source': reason.value,
        'stage': stage,
    }
    if files_count is not None:
        detail['files_count'] = files_count
    if error is not None:
        detail['error'] = error
    detail['cloud_attempted'] = cloud_attempted
    if cloud_attempted:
        detail['cloud_ok'] = cloud_ok
        if cloud_ok is False and cloud_error is not None:
            detail['cloud_error'] = cloud_error
    try:
        append_event(
            'archive_run',
            detail=detail,
            severity=severity,
            result=result,
        )
    except Exception:
        # Журнал не должен ронять архивацию
        pass


# ---------------------------------------------------------------------------
# Обёртка для GUI: «сделать архивацию один раз»
# ---------------------------------------------------------------------------

def do_archive_once(
    project_root: str | os.PathLike,
    settings: dict,
    reason: ArchiveReason = ArchiveReason.MANUAL,
    now: datetime | None = None,
) -> ArchiveFlowResult:
    """Синхронно выполнить полный цикл архивации.

    Внутри:
    1. get_changed_files(project_root)
    2. барьер синтаксиса по набору (vault/ и удалённые — skipped)
    3. run_archive_flow(...)
    4. при ok=True — обновить last_archive_time в settings.json.

    Возвращает ArchiveFlowResult. Исключений не бросает
    (все ошибки попадают в результат).

    Используется:
    - ui/git/git_archive.run_archive (в потоке);
    - ui/gui._archive_tick (таймер);
    - ui/gui.on_closing (синхронно, при закрытии окна).

    Не делает: не показывает диалогов, не пишет в панель GUI,
    не дёргает спиннеры. Только работа и сохранение времени.
    """
    from core import settings as app_settings
    from core.files import get_changed_files

    now = now or datetime.now()

    # 1. Список изменённых файлов
    try:
        files = get_changed_files(project_root)
    except Exception as e:
        return ArchiveFlowResult(
            ok=False,
            stage='pc',
            pc_error='git_error',
            pc_message=f'Не удалось получить список файлов: {e}',
        )

    # 1.1 Добавляем файлы из vault/ (они вне git)
    from core.files import get_vault_files
    vault_files = get_vault_files(project_root)
    if files is not None:
        files.extend(vault_files)
    else:
        files = vault_files

    # 1.2 Барьер синтаксиса: «всё или ничего» по набору
    from core.syntax.barrier import check_changed_files
    barrier = check_changed_files(files, project_root)
    if not barrier.ok:
        return ArchiveFlowResult(
            ok=False,
            stage='syntax',
            issues=barrier.issues,
        )

    # 2. Прогон архивации
    result = run_archive_flow(
        project_root,
        files,
        reason,
        settings,
        now=now,
    )

    # 3. Успех — обновить last_archive_time
    #    ('done' — полный успех; 'cloud' — диск ок, облако упало — тоже
    #    считаем «архив создан», время обновляем, чтобы таймер не дёргал
    #    снова по этому же изменению.)
    if result.stage in ('done', 'cloud'):
        try:
            settings['last_archive_time'] = now.timestamp()
            app_settings.save_settings(settings)
        except Exception:
            # Настройки не сохранились — не критично для архивации
            pass

    return result

# ---------------------------------------------------------------------------
# Полный архив: отдельный путь, не связан с delta
# ---------------------------------------------------------------------------

def run_full_archive_flow(
    project_root: str | os.PathLike,
    reason: ArchiveReason,
    settings: dict,
    now: datetime | None = None,
) -> ArchiveFlowResult:
    """Полный архив проекта: диск → облако.

    В отличие от run_archive_flow:
    - не требует списка изменённых файлов (архивируется всё дерево);
    - не ротирует архивы (full-*.zip не смываются автоматикой);
    - не пишет в журнал неудач (full-архив ручной, ошибка видна в GUI).

    Возвращает ArchiveFlowResult (stage: 'pc' | 'cloud' | 'done').
    Исключений не бросает.
    """
    now = now or datetime.now()

    # Шаг 1: создать полный архив на диск
    archiver = FullArchiver(project_root)
    archive_result = archiver.create_full_archive(reason, now=now)

    if not archive_result.ok:
        _log_archive_run(
            project_root, reason, stage='full',
            error=archive_result.error,
            severity='warn', result='fail',
        )
        return ArchiveFlowResult(
            ok=False,
            stage='pc',
            pc_error=archive_result.error,
            pc_message=archive_result.message,
        )

    archive_path = archive_result.path

    # Шаг 2: облако (если включено)
    cloud_enabled = bool(settings.get('cloud_enabled', False))
    cloud_path: Path | None = None
    cloud_error: str | None = None
    cloud_message: str | None = None

    if cloud_enabled:
        cloud_dir = settings.get('cloud_dir', '')
        if not cloud_dir:
            cloud_error = 'cloud_dir_missing'
            cloud_message = 'Папка облака не задана в настройках'
        else:
            copy_result = copy_to_cloud(archive_path, cloud_dir)
            if not copy_result.ok:
                cloud_error = copy_result.error
                cloud_message = copy_result.message

        if cloud_error is not None:
            _log_archive_run(
                project_root, reason, stage='full',
                files_count=getattr(archive_result, 'files_count', None),
                cloud_attempted=True, cloud_ok=False,
                cloud_error=cloud_error,
                severity='warn', result='ok',
            )
            return ArchiveFlowResult(
                ok=False,
                stage='cloud',
                archive_path=archive_path,
                cloud_attempted=True,
                cloud_error=cloud_error,
                cloud_message=cloud_message,
            )

        cloud_path = copy_result.path

    _log_archive_run(
        project_root, reason, stage='full',
        files_count=getattr(archive_result, 'files_count', None),
        cloud_attempted=cloud_enabled,
        cloud_ok=True if cloud_enabled else None,
    )

    return ArchiveFlowResult(
        ok=True,
        stage='done',
        archive_path=archive_path,
        cloud_path=cloud_path,
        cloud_attempted=cloud_enabled,
    )


def do_full_archive_once(
    project_root: str | os.PathLike,
    settings: dict,
    reason: ArchiveReason = ArchiveReason.MANUAL,
    now: datetime | None = None,
) -> ArchiveFlowResult:
    """Синхронно выполнить полный архив один раз.

    В отличие от do_archive_once:
    - не вызывает get_changed_files (full-архив не зависит от изменений);
    - не обновляет last_archive_time (это время delta-таймера).

    Используется: ui/git/git_archive.py (в потоке).
    """
    now = now or datetime.now()

    return run_full_archive_flow(
        project_root,
        reason,
        settings,
        now=now,
    )
