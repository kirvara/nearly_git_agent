# -*- coding: utf-8 -*-
"""Журнал неудачных попыток архивации.

Хранит НЕУДАЧНЫЕ попытки — чтобы при следующем запуске
программа могла предложить пользователю повторить.

Успешные попытки закрывают предыдущие неудачи: помечают их
resolved=True с временем resolved_at. Сами записи не удаляются —
остаётся история: была неудача тогда-то, закрыта тогда-то.
При запуске GUI показывает только незакрытые (resolved=False).

Файл данных: <project_root>/archives/.journal.json
Точка в начале имени, чтобы не мешать glob("*.zip") в ротации.

Формат: JSON-список записей JournalEntry.

Ключевые решения:
- Атомарная запись: tmp-файл → os.replace.
- Битый журнал не ломает программу: load_journal вернёт [].
- Лимит записей задаётся снаружи (journal_max_entries в настройках).
- Запись удаляется по уникальному ключу started_at.
- mark_resolved закрывает ВСЕ незакрытые записи одним успехом.
- format_pending_message — чистая функция для GUI (тестируется без Tk).
- log_failure — отдельный текстовый лог с подробностями (пишется
  из archive_flow при неудаче, независимо от journal_max_entries).
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path


JOURNAL_FILENAME = ".journal.json"
JOURNAL_LOG_FILENAME = ".journal.log"
ARCHIVES_DIRNAME = "archives"

# Человекочитаемые названия причин (для GUI)
REASON_LABELS = {
    'manual': 'вручную',
    'timer': 'по таймеру',
    'close': 'при закрытии',
}

# Человекочитаемые названия категорий ошибок (для GUI).
# Машиночитаемые коды (pc_error, cloud_error) пользователю не
# показываем — только перевод. Если категории нет в словаре,
# показывается как есть (fallback).
ERROR_LABELS = {
    'empty_files': 'нечего архивировать (нет изменений)',
    'os_error': 'ошибка файловой системы',
    'source_missing': 'исходный файл не найден',
    'cloud_dir_missing': 'папка облака не найдена',
    'unknown': 'неизвестная ошибка',
}


@dataclass
class JournalEntry:
    """Одна неудачная попытка архивации."""
    started_at: str                       # ISO, уникальный ключ
    reason: str                           # 'manual' | 'timer' | 'close'
    files: list[dict] = field(default_factory=list)
    pc_ok: bool = False
    pc_error: str | None = None
    pc_message: str | None = None
    cloud_attempted: bool = False
    cloud_ok: bool | None = None
    cloud_error: str | None = None
    cloud_message: str | None = None
    completed: bool = False
    resolved: bool = False
    resolved_at: str | None = None


# ---------------------------------------------------------------------------
# Пути
# ---------------------------------------------------------------------------

def _journal_path(project_root: str | os.PathLike) -> Path:
    """Путь к файлу журнала."""
    return Path(project_root).resolve() / ARCHIVES_DIRNAME / JOURNAL_FILENAME


def _journal_log_path(project_root: str | os.PathLike) -> Path:
    """Путь к текстовому логу подробностей."""
    return Path(project_root).resolve() / ARCHIVES_DIRNAME / JOURNAL_LOG_FILENAME


# ---------------------------------------------------------------------------
# Чтение / запись
# ---------------------------------------------------------------------------

def load_journal(project_root: str | os.PathLike) -> list[JournalEntry]:
    """Прочитать журнал.

    Возвращает [] если:
    - файла нет,
    - файл битый (не JSON или не список),
    - записи не соответствуют структуре.

    Битый журнал не должен ронять программу.
    """
    path = _journal_path(project_root)
    if not path.is_file():
        return []

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    if not isinstance(raw, list):
        return []

    entries: list[JournalEntry] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            entries.append(JournalEntry(**item))
        except TypeError:
            # лишние/недостающие поля — пропускаем запись
            continue
    return entries


def save_journal(
    project_root: str | os.PathLike,
    entries: list[JournalEntry],
) -> None:
    """Записать журнал атомарно.

    Пишем во временный файл рядом, потом os.replace — атомарная
    подмена. При сбое посередине исходный журнал не пострадает.
    """
    path = _journal_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp = path.with_suffix(path.suffix + ".tmp")
    data = [asdict(e) for e in entries]
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Операции с записями
# ---------------------------------------------------------------------------

def append_failure(
    project_root: str | os.PathLike,
    entry: JournalEntry,
    max_entries: int = 20,
) -> None:
    """Добавить запись о неудаче и обрезать журнал до max_entries.

    Обрезаются самые старые записи (в начале списка).
    max_entries <= 0 — запись не сохраняется (журнал выключен).

    ВАЖНО: лог подробностей пишется отдельно — log_failure.
    Здесь только журнал.
    """
    if max_entries <= 0:
        return

    entries = load_journal(project_root)
    entries.append(entry)

    if len(entries) > max_entries:
        entries = entries[-max_entries:]

    save_journal(project_root, entries)


def remove_entry(
    project_root: str | os.PathLike,
    started_at: str,
) -> None:
    """Удалить запись по ключу started_at.

    Если запись не найдена — ничего не делает.
    Если журнал опустел — файл остаётся с пустым списком []
    (не удаляем, чтобы не путаться с «журнала нет»).
    """
    entries = load_journal(project_root)
    filtered = [e for e in entries if e.started_at != started_at]
    if len(filtered) == len(entries):
        return
    save_journal(project_root, filtered)


def clear_journal(project_root: str | os.PathLike) -> None:
    """Полностью очистить журнал (удалить файл).

    Лог подробностей НЕ трогаем — он живёт своей жизнью.
    """
    path = _journal_path(project_root)
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def mark_resolved(
    project_root: str | os.PathLike,
    resolved_at: str,
) -> int:
    """Пометить все незакрытые неудачи как resolved.

    Вызывается после успешной архивации. Возвращает количество
    закрытых записей. Если закрывать нечего — 0, файл не трогается.
    """
    entries = load_journal(project_root)
    count = 0
    for e in entries:
        if not e.resolved:
            e.resolved = True
            e.resolved_at = resolved_at
            count += 1
    if count > 0:
        save_journal(project_root, entries)
    return count


def pending_entries(project_root: str | os.PathLike) -> list[JournalEntry]:
    """Записи, требующие внимания: не завершены и не закрыты.

    Их показывает GUI при запуске.
    """
    return [
        e for e in load_journal(project_root)
        if not e.completed and not e.resolved
    ]


# ---------------------------------------------------------------------------
# Лог подробностей
# ---------------------------------------------------------------------------

def _format_log_block(entry: JournalEntry) -> str:
    """Одна неудача — блок текста для .journal.log."""
    lines = [
        '=' * 60,
        f'started_at: {entry.started_at}',
        f'reason: {entry.reason}',
        f'files: {len(entry.files)} шт.',
        f'pc_ok: {entry.pc_ok}',
    ]
    if entry.pc_error:
        lines.append(f'pc_error: {entry.pc_error}')
    if entry.pc_message:
        lines.append(f'pc_message: {entry.pc_message}')
    if entry.cloud_attempted:
        lines.append(f'cloud_attempted: {entry.cloud_attempted}')
        lines.append(f'cloud_ok: {entry.cloud_ok}')
        if entry.cloud_error:
            lines.append(f'cloud_error: {entry.cloud_error}')
        if entry.cloud_message:
            lines.append(f'cloud_message: {entry.cloud_message}')
    # Файлы (по одному в строке, если есть)
    if entry.files:
        lines.append('files detail:')
        for f in entry.files:
            rel = f.get('rel_path', '?')
            status = f.get('status', '?')
            lines.append(f'  - {rel} [{status}]')
    lines.append('')
    return '\n'.join(lines)


def log_failure(
    project_root: str | os.PathLike,
    entry: JournalEntry,
) -> None:
    """Дописать подробности неудачи в .journal.log.

    Вызывается из archive_flow при неудаче — независимо от того,
    сохранилась ли запись в журнале (journal_max_entries может
    быть 0). Лог — текстовый, append, читаемый глазами.

    Если записать не удалось (нет прав, нет места) — молча
    проглатываем: лог не должен ронять архивацию.
    """
    path = _journal_log_path(project_root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(_format_log_block(entry))
    except OSError:
        # Лог — вспомогательный. Молча.
        pass


# ---------------------------------------------------------------------------
# Форматирование для GUI
# ---------------------------------------------------------------------------

def _format_started_at(iso: str) -> str:
    """ISO → 'DD.MM HH:MM'. При ошибке — возвращает исходную строку."""
    try:
        dt = datetime.fromisoformat(iso)
        return dt.strftime('%d.%m %H:%M')
    except (ValueError, TypeError):
        return iso


def _label_reason(code: str | None) -> str:
    """Перевод reason в человекочитаемое. Fallback — как есть."""
    if not code:
        return 'неизвестно'
    return REASON_LABELS.get(code, code)


def _label_error(code: str | None) -> str:
    """Перевод категории ошибки. Fallback — как есть."""
    if not code:
        return ERROR_LABELS['unknown']
    return ERROR_LABELS.get(code, code)


def format_pending_message(entries: list[JournalEntry]) -> str:
    """Сформировать текст сообщения о незакрытых неудачах.

    Чистая функция — без Tkinter, тестируется отдельно.

    Контракт: entries непустой (вызывающий проверяет pending_entries).
    Показывает ТОЛЬКО последнюю (самую свежую) неудачу — она
    актуальнее всего. Остальные — счётчиком.
    Подробности (машиночитаемые коды, сырые message ОС) — в лог,
    в сообщении только человекочитаемая причина и путь к логу.
    """
    if not entries:
        return ''

    total = len(entries)
    # Свежая — последняя в списке (append в конец)
    last = entries[-1]

    ts = _format_started_at(last.started_at)
    reason = _label_reason(last.reason)

    lines = [
        f'Предыдущая попытка архивации ({ts}, {reason}) не удалась.',
        '',
    ]

    # Причина: ПК или облако (или оба)
    if not last.pc_ok:
        # Диск не создан — облако не трогали
        lines.append(f'Причина (ПК): {_label_error(last.pc_error)}.')
    elif last.cloud_attempted and not last.cloud_ok:
        # ПК ок, но облако упало
        lines.append('Архив создан на ПК, но не скопирован в облако.')
        lines.append(f'Причина (облако): {_label_error(last.cloud_error)}.')

    # Счётчик остальных
    if total > 1:
        lines.append(f'Ещё {total - 1} более ранних неудачных попыток не закрыто.')

    lines.append('')
    lines.append(f'Подробности: {ARCHIVES_DIRNAME}/{JOURNAL_LOG_FILENAME}')

    return '\n'.join(lines)