"""Тесты для core/logger.py.

Полное покрытие без моков:
- Пути и имена папок из настроек (через реальный settings.json)
- Запись/чтение JSONL, обработка битых строк
- Логика возобновления сессии (resumed) с кастомными порогами
- Работа с архивами и ошибками ФС
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# Делаем core импортируемым при запуске из корня проекта
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import settings as app_settings
from core.logger import (
    JOURNAL_FILE,
    append_event,
    close_session,
    get_logs_dir,
    journal_path,
    latest_archive_mtime,
    read_events,
    read_last_session,
    start_session,
)


def _ts_minutes_ago(minutes: int) -> str:
    """ISO-время N минут назад с локальным смещением."""
    dt = datetime.now().astimezone() - timedelta(minutes=minutes)
    return dt.isoformat(timespec="seconds")


def _write_event(
    path: Path,
    op: str,
    ts: str | None = None,
    detail: dict | None = None,
) -> dict:
    """Записать событие в журнал вручную (минуя append_event)."""
    event = {
        "ts": ts if ts is not None else
        datetime.now().astimezone().isoformat(timespec="seconds"),
        "op": op,
        "severity": "info",
        "result": "ok",
        "detail": detail if detail is not None else {},
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


class LoggerTestCase(unittest.TestCase):
    """Общая база: временный корень и штатная подмена настроек."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # Сохраняем прежний корень настроек и вернём в cleanup
        self._saved_root = app_settings.get_default_root()
        app_settings.set_default_root(self.root)
        self.addCleanup(self._restore_settings)
        self.addCleanup(self.tmp.cleanup)
        # Путь к журналу для текущего временного корня
        self.journal = journal_path(self.root)

    def _restore_settings(self):
        app_settings.set_default_root(self._saved_root)


class TestPaths(unittest.TestCase):
    def test_journal_path_default_name(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = journal_path(tmp.name)
        self.assertEqual(os.path.basename(path), JOURNAL_FILE)
        self.assertEqual(Path(path).parent.name, ".nga_logs")


class TestAppendEvent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.journal = self.root / ".nga_logs" / "sessions.jsonl"
        self.addCleanup(self.tmp.cleanup)

    def test_creates_dir_lazily(self):
        self.assertFalse(self.journal.parent.exists())
        rec = append_event("session_start", path=self.journal)
        self.assertIsNotNone(rec)
        self.assertTrue(self.journal.parent.exists())

    def test_writes_single_json_line_with_keys(self):
        append_event("session_start", path=self.journal)
        lines = self.journal.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        event = json.loads(lines[0])
        for key in ("ts", "op", "severity", "result", "detail"):
            self.assertIn(key, event)
        self.assertEqual(event["op"], "session_start")
        dt = datetime.fromisoformat(event["ts"])
        self.assertIsNotNone(dt.tzinfo)

    def test_two_events_chronological(self):
        append_event("session_start", path=self.journal)
        append_event("session_close", path=self.journal)
        lines = self.journal.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        first = json.loads(lines[0])
        second = json.loads(lines[1])
        self.assertEqual(first["op"], "session_start")
        self.assertEqual(second["op"], "session_close")
        # ts не убывает: журнал только дописывается
        first_ts = datetime.fromisoformat(first["ts"])
        second_ts = datetime.fromisoformat(second["ts"])
        self.assertLessEqual(first_ts, second_ts)

    def test_write_error_returns_none(self):
        # Реальная ошибка ФС: на месте папки — файл
        blocker = self.root / "blocker.txt"
        blocker.write_text("не папка", encoding="utf-8")
        bad_path = blocker / "sessions.jsonl"
        result = append_event("session_start", path=bad_path)
        self.assertIsNone(result)


class TestReadEvents(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.journal = self.root / ".nga_logs" / "sessions.jsonl"
        self.addCleanup(self.tmp.cleanup)

    def test_missing_file_returns_empty(self):
        self.assertEqual(read_events(self.journal), [])

    def test_unreadable_file_returns_empty(self):
        # Реальная ошибка ФС: путь указывает на папку
        os.makedirs(self.journal)
        self.assertEqual(read_events(self.journal), [])

    def test_broken_lines_skipped(self):
        os.makedirs(self.journal.parent)
        self.journal.write_text(
            "мусор\n"
            '{"op": "broken"\n'
            "\n"
            '42\n',
            encoding="utf-8",
        )
        _write_event(self.journal, "session_close",
                     detail={"session_id": "s1"})
        events = read_events(self.journal)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["detail"]["session_id"], "s1")

    def test_all_garbage_returns_empty(self):
        os.makedirs(self.journal.parent)
        self.journal.write_text("мусор\n{oops}\n", encoding="utf-8")
        self.assertEqual(read_events(self.journal), [])
        self.assertIsNone(read_last_session(self.journal))


class TestReadLastSession(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.journal = Path(self.tmp.name) / ".nga_logs" / "sessions.jsonl"
        self.addCleanup(self.tmp.cleanup)

    def test_skips_non_session_events(self):
        _write_event(self.journal, "some_other_op")
        _write_event(self.journal, "session_close",
                     detail={"session_id": "s1"})
        ev = read_last_session(self.journal)
        self.assertEqual(ev["op"], "session_close")
        self.assertEqual(ev["detail"]["session_id"], "s1")

    def test_last_close_wins(self):
        _write_event(self.journal, "session_start",
                     detail={"session_id": "a"})
        _write_event(self.journal, "session_close",
                     detail={"session_id": "a"})
        _write_event(self.journal, "session_start",
                     detail={"session_id": "b"})
        ev = read_last_session(self.journal)
        self.assertEqual(ev["op"], "session_start")
        self.assertEqual(ev["detail"]["session_id"], "b")


class TestLatestArchiveMtime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_missing_dir_returns_none(self):
        self.assertIsNone(latest_archive_mtime(self.root))

    def test_empty_dir_returns_none(self):
        (self.root / "archives").mkdir()
        self.assertIsNone(latest_archive_mtime(self.root))

    def test_newest_full_or_delta_wins(self):
        archives = self.root / "archives"
        archives.mkdir()
        (archives / "full-2026.zip").write_text("a", encoding="utf-8")
        (archives / "delta-x.zip").write_text("b", encoding="utf-8")
        (archives / "other.zip").write_text("c", encoding="utf-8")
        (archives / "notes.txt").write_text("d", encoding="utf-8")
        os.utime(archives / "full-2026.zip", (1000, 1000))
        os.utime(archives / "delta-x.zip", (2000, 2000))
        # посторонний zip свежее всех — но не учитывается
        os.utime(archives / "other.zip", (3000, 3000))
        self.assertEqual(latest_archive_mtime(self.root), 2000)


class TestStartSession(LoggerTestCase):
    def test_first_session_in_empty_journal(self):
        rec = start_session(self.root)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["op"], "session_start")
        detail = rec["detail"]
        self.assertFalse(detail["resumed"])
        self.assertIsNone(detail["prev_end"])
        self.assertIsNone(detail["gap_min"])
        self.assertIsNone(detail["archive_mtime"])

    def test_uuid_format(self):
        rec = start_session(self.root)
        sid = rec["detail"]["session_id"]
        self.assertEqual(str(uuid.UUID(sid)), sid)
        # в записи журнала тот же id
        events = read_events(self.journal)
        self.assertEqual(events[-1]["detail"]["session_id"], sid)

    def test_resume_small_gap(self):
        ts = _ts_minutes_ago(5)
        _write_event(self.journal, "session_close",
                     ts=ts, detail={"session_id": "old"})
        rec = start_session(self.root)
        detail = rec["detail"]
        self.assertTrue(detail["resumed"])
        self.assertEqual(detail["prev_end"], ts)
        # gap округляется до 0.1: около 5 минут
        self.assertAlmostEqual(detail["gap_min"], 5.0, delta=0.2)

    def test_no_resume_large_gap(self):
        ts = _ts_minutes_ago(60 * 24 * 3)
        _write_event(self.journal, "session_close",
                     ts=ts, detail={"session_id": "old"})
        rec = start_session(self.root)
        detail = rec["detail"]
        self.assertFalse(detail["resumed"])
        self.assertAlmostEqual(detail["gap_min"], 4320.0, delta=1.0)

    def test_dangling_start_not_resumed(self):
        # Повисший session_start (жёсткий рестарт): паузу не считаем
        ts = _ts_minutes_ago(1)
        _write_event(self.journal, "session_start",
                     ts=ts, detail={"session_id": "old"})
        rec = start_session(self.root)
        detail = rec["detail"]
        self.assertFalse(detail["resumed"])
        self.assertIsNone(detail["gap_min"])
        self.assertEqual(detail["prev_end"], ts)


class TestCloseSession(LoggerTestCase):
    def test_writes_close_with_session_id(self):
        close_session("abc-123", root=self.root)
        events = read_events(self.journal)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["op"], "session_close")
        self.assertEqual(events[0]["detail"]["session_id"], "abc-123")

    def test_none_session_id_still_writes(self):
        # Фиксируем фактическое поведение: событие пишется,
        # session_id в detail — None
        rec = close_session(None, root=self.root)
        self.assertIsNotNone(rec)
        events = read_events(self.journal)
        self.assertEqual(events[0]["op"], "session_close")
        self.assertIsNone(events[0]["detail"]["session_id"])

    def test_repeated_close_ok(self):
        close_session("abc-123", root=self.root)
        rec = close_session("abc-123", root=self.root)
        self.assertIsNotNone(rec)
        events = read_events(self.journal)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1]["detail"]["session_id"], "abc-123")


class TestFullCycle(LoggerTestCase):
    def test_start_close_start_resumed(self):
        first = start_session(self.root)
        self.assertFalse(first["detail"]["resumed"])
        sid = first["detail"]["session_id"]
        close_session(sid, root=self.root)
        second = start_session(self.root)
        detail = second["detail"]
        # мгновенный рестарт: пауза доли минуты, resumed=True
        self.assertTrue(detail["resumed"])
        self.assertEqual(detail["gap_min"], 0.0)
        # новый id не совпадает со старым
        self.assertNotEqual(detail["session_id"], sid)
        # prev_end = ts закрытия первой сессии
        events = read_events(self.journal)
        self.assertEqual(events[1]["op"], "session_close")
        self.assertEqual(detail["prev_end"], events[1]["ts"])


class TestSettingsApplied(LoggerTestCase):
    """Настройки влияют на поведение — через настоящий settings.json."""

    def _save(self, **overrides):
        data = dict(app_settings.DEFAULT_SETTINGS)
        data.update(overrides)
        ok = app_settings.save_settings(data)
        self.assertTrue(ok)
        return data

    def test_logs_dir_name_from_settings(self):
        # Кастомное имя папки журнала из settings.json
        self._save(logs_dir_name=".custom_logs")
        self.assertEqual(Path(get_logs_dir(self.root)).name,
                         ".custom_logs")
        self.assertEqual(Path(journal_path(self.root)).parent.name,
                         ".custom_logs")

    def test_custom_resume_limit(self):
        # Порог 0.1 мин: пауза в минуту — уже не продолжение
        ts = _ts_minutes_ago(1)
        _write_event(self.journal, "session_close",
                     ts=ts, detail={"session_id": "old"})
        self._save(session_resume_gap_min=0.1)
        rec = start_session(self.root)
        self.assertFalse(rec["detail"]["resumed"])

    def test_wide_resume_limit(self):
        # Порог сутки: пауза в 20 часов — всё ещё продолжение
        ts = _ts_minutes_ago(20 * 60)
        _write_event(self.journal, "session_close",
                     ts=ts, detail={"session_id": "old"})
        self._save(session_resume_gap_min=24 * 60)
        rec = start_session(self.root)
        detail = rec["detail"]
        self.assertTrue(detail["resumed"])
        self.assertAlmostEqual(detail["gap_min"], 1200.0, delta=0.2)


if __name__ == "__main__":
    unittest.main()
