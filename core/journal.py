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
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


JOURNAL_FILENAME = ".journal.json"
ARCHIVES_DIRNAME = "archives"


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
    """Полностью очистить журнал (удалить файл)."""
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