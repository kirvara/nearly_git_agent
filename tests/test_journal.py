# -*- coding: utf-8 -*-
"""Тесты для core/journal.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.journal import (  # noqa: E402
    ARCHIVES_DIRNAME,
    ERROR_LABELS,
    JOURNAL_FILENAME,
    JOURNAL_LOG_FILENAME,
    JournalEntry,
    append_failure,
    clear_journal,
    format_pending_message,
    load_journal,
    log_failure,
    mark_resolved,
    pending_entries,
    remove_entry,
    save_journal,
)


class TestJournalPath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_path_location(self):
        from core.journal import _journal_path
        p = _journal_path(self.root)
        self.assertEqual(p.parent.name, ARCHIVES_DIRNAME)
        self.assertEqual(p.name, JOURNAL_FILENAME)

    def test_log_path_location(self):
        from core.journal import _journal_log_path
        p = _journal_log_path(self.root)
        self.assertEqual(p.parent.name, ARCHIVES_DIRNAME)
        self.assertEqual(p.name, JOURNAL_LOG_FILENAME)


class TestLoadSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _entry(self, started_at="2026-10-10T18:37:00"):
        return JournalEntry(
            started_at=started_at,
            reason="manual",
            files=[{"rel_path": "a.py", "status": "M"}],
            pc_ok=False,
            pc_error="os_error",
            pc_message="disk full",
            completed=False,
        )

    def test_load_missing_returns_empty(self):
        self.assertEqual(load_journal(self.root), [])

    def test_save_then_load_roundtrip(self):
        entry = self._entry()
        save_journal(self.root, [entry])
        loaded = load_journal(self.root)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].started_at, entry.started_at)
        self.assertEqual(loaded[0].reason, "manual")
        self.assertEqual(loaded[0].pc_error, "os_error")
        self.assertFalse(loaded[0].pc_ok)

    def test_save_creates_archives_dir(self):
        self.assertFalse((self.root / ARCHIVES_DIRNAME).exists())
        save_journal(self.root, [self._entry()])
        self.assertTrue((self.root / ARCHIVES_DIRNAME).is_dir())

    def test_load_broken_json_returns_empty(self):
        d = self.root / ARCHIVES_DIRNAME
        d.mkdir()
        (d / JOURNAL_FILENAME).write_text("{not json", encoding="utf-8")
        self.assertEqual(load_journal(self.root), [])

    def test_load_non_list_returns_empty(self):
        d = self.root / ARCHIVES_DIRNAME
        d.mkdir()
        (d / JOURNAL_FILENAME).write_text('{"a": 1}', encoding="utf-8")
        self.assertEqual(load_journal(self.root), [])

    def test_load_skips_bad_entries(self):
        d = self.root / ARCHIVES_DIRNAME
        d.mkdir()
        good = {
            "started_at": "2026-10-10T18:37:00",
            "reason": "manual",
            "files": [],
            "pc_ok": False,
            "completed": False,
        }
        bad = {"unknown_field": 1}
        (d / JOURNAL_FILENAME).write_text(
            json.dumps([good, bad]), encoding="utf-8"
        )
        loaded = load_journal(self.root)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].reason, "manual")

    def test_atomic_replace_no_tmp_left(self):
        save_journal(self.root, [self._entry()])
        d = self.root / ARCHIVES_DIRNAME
        tmp_files = list(d.glob("*.tmp"))
        self.assertEqual(tmp_files, [])

    def test_default_resolved_false(self):
        """Новая запись по умолчанию resolved=False, resolved_at=None."""
        entry = self._entry()
        self.assertFalse(entry.resolved)
        self.assertIsNone(entry.resolved_at)

    def test_resolved_fields_roundtrip(self):
        """Поля resolved / resolved_at сохраняются и читаются."""
        entry = self._entry()
        entry.resolved = True
        entry.resolved_at = "2026-10-10T19:00:00"
        save_journal(self.root, [entry])

        loaded = load_journal(self.root)
        self.assertTrue(loaded[0].resolved)
        self.assertEqual(loaded[0].resolved_at, "2026-10-10T19:00:00")


class TestAppendFailure(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _entry(self, started_at):
        return JournalEntry(
            started_at=started_at,
            reason="manual",
            files=[],
            pc_ok=False,
            completed=False,
        )

    def test_append_one(self):
        append_failure(self.root, self._entry("2026-10-10T10:00:00"))
        self.assertEqual(len(load_journal(self.root)), 1)

    def test_append_many_preserves_order(self):
        for i in range(3):
            append_failure(
                self.root,
                self._entry(f"2026-10-10T1{i}:00:00"),
            )
        entries = load_journal(self.root)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].started_at, "2026-10-10T10:00:00")
        self.assertEqual(entries[2].started_at, "2026-10-10T12:00:00")

    def test_limit_trims_oldest(self):
        for i in range(5):
            append_failure(
                self.root,
                self._entry(f"2026-10-10T1{i}:00:00"),
                max_entries=3,
            )
        entries = load_journal(self.root)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].started_at, "2026-10-10T12:00:00")
        self.assertEqual(entries[2].started_at, "2026-10-10T14:00:00")

    def test_max_entries_zero_disables(self):
        append_failure(
            self.root,
            self._entry("2026-10-10T10:00:00"),
            max_entries=0,
        )
        self.assertEqual(load_journal(self.root), [])

    def test_max_entries_negative_disables(self):
        append_failure(
            self.root,
            self._entry("2026-10-10T10:00:00"),
            max_entries=-5,
        )
        self.assertEqual(load_journal(self.root), [])

    def test_append_failure_resolved_false(self):
        """append_failure создаёт запись с resolved=False."""
        append_failure(self.root, self._entry("2026-10-10T10:00:00"))
        entries = load_journal(self.root)
        self.assertFalse(entries[0].resolved)
        self.assertIsNone(entries[0].resolved_at)


class TestMarkResolved(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _entry(self, started_at, resolved=False, resolved_at=None):
        return JournalEntry(
            started_at=started_at,
            reason="manual",
            files=[],
            pc_ok=False,
            completed=False,
            resolved=resolved,
            resolved_at=resolved_at,
        )

    def test_no_entries_returns_zero(self):
        """Пустой журнал — 0 закрытых, файл не создан."""
        self.assertEqual(mark_resolved(self.root, "2026-10-10T20:00:00"), 0)
        self.assertEqual(load_journal(self.root), [])

    def test_closes_all_unresolved(self):
        """Один успех закрывает все незакрытые записи."""
        save_journal(self.root, [
            self._entry("2026-10-10T10:00:00"),
            self._entry("2026-10-10T11:00:00"),
        ])
        count = mark_resolved(self.root, "2026-10-10T20:00:00")
        self.assertEqual(count, 2)

        entries = load_journal(self.root)
        for e in entries:
            self.assertTrue(e.resolved)
            self.assertEqual(e.resolved_at, "2026-10-10T20:00:00")

    def test_skips_already_resolved(self):
        """Уже закрытые записи не трогаются."""
        save_journal(self.root, [
            self._entry(
                "2026-10-10T10:00:00",
                resolved=True,
                resolved_at="2026-10-10T15:00:00",
            ),
            self._entry("2026-10-10T11:00:00"),
        ])
        count = mark_resolved(self.root, "2026-10-10T20:00:00")
        self.assertEqual(count, 1)

        entries = load_journal(self.root)
        # Первая осталась с прежним resolved_at
        self.assertEqual(entries[0].resolved_at, "2026-10-10T15:00:00")
        # Вторая получила новый
        self.assertEqual(entries[1].resolved_at, "2026-10-10T20:00:00")

    def test_nothing_to_close_returns_zero(self):
        """Все уже закрыты — 0, файл не перезаписывается."""
        save_journal(self.root, [
            self._entry(
                "2026-10-10T10:00:00",
                resolved=True,
                resolved_at="2026-10-10T15:00:00",
            ),
        ])
        count = mark_resolved(self.root, "2026-10-10T20:00:00")
        self.assertEqual(count, 0)

        entries = load_journal(self.root)
        self.assertEqual(entries[0].resolved_at, "2026-10-10T15:00:00")


class TestRemoveEntry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _entry(self, started_at):
        return JournalEntry(
            started_at=started_at,
            reason="manual",
            files=[],
            pc_ok=False,
            completed=False,
        )

    def test_remove_existing(self):
        save_journal(self.root, [
            self._entry("2026-10-10T10:00:00"),
            self._entry("2026-10-10T11:00:00"),
        ])
        remove_entry(self.root, "2026-10-10T10:00:00")
        entries = load_journal(self.root)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].started_at, "2026-10-10T11:00:00")

    def test_remove_missing_no_change(self):
        save_journal(self.root, [self._entry("2026-10-10T10:00:00")])
        remove_entry(self.root, "9999-99-99T99:99:99")
        self.assertEqual(len(load_journal(self.root)), 1)

    def test_remove_on_empty_journal(self):
        remove_entry(self.root, "2026-10-10T10:00:00")
        self.assertEqual(load_journal(self.root), [])


class TestClearJournal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clear_removes_file(self):
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual",
                files=[],
            )
        ])
        clear_journal(self.root)
        self.assertEqual(load_journal(self.root), [])

    def test_clear_when_missing(self):
        clear_journal(self.root)  # не должно упасть
        self.assertEqual(load_journal(self.root), [])

    def test_clear_does_not_touch_log(self):
        """clear_journal не трогает .journal.log."""
        save_journal(self.root, [
            JournalEntry(started_at="2026-10-10T10:00:00",
                         reason="manual", files=[])
        ])
        log_failure(self.root, JournalEntry(
            started_at="2026-10-10T10:00:00",
            reason="manual", files=[],
        ))
        d = self.root / ARCHIVES_DIRNAME
        self.assertTrue((d / JOURNAL_LOG_FILENAME).is_file())

        clear_journal(self.root)

        self.assertFalse((d / JOURNAL_FILENAME).is_file())
        self.assertTrue((d / JOURNAL_LOG_FILENAME).is_file())


class TestPendingEntries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_incomplete_and_unresolved(self):
        """pending = не completed И не resolved."""
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual", files=[],
                completed=False, resolved=False,
            ),
            JournalEntry(
                started_at="2026-10-10T11:00:00",
                reason="manual", files=[],
                completed=True, resolved=False,
            ),
            JournalEntry(
                started_at="2026-10-10T12:00:00",
                reason="manual", files=[],
                completed=False, resolved=True,
                resolved_at="2026-10-10T13:00:00",
            ),
        ])
        pending = pending_entries(self.root)
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].started_at, "2026-10-10T10:00:00")

    def test_empty_when_all_resolved(self):
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual", files=[],
                completed=False, resolved=True,
                resolved_at="2026-10-10T11:00:00",
            ),
        ])
        self.assertEqual(pending_entries(self.root), [])

    def test_empty_when_all_complete(self):
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual", files=[], completed=True,
            ),
        ])
        self.assertEqual(pending_entries(self.root), [])


class TestFormatPendingMessage(unittest.TestCase):
    """Тесты format_pending_message — чистой функции для GUI.

    Контракт: показываем ТОЛЬКО последнюю (свежую) неудачу,
    остальные — счётчиком. Причины — человекочитаемые.
    """

    def _entry(
        self,
        started_at="2026-10-10T18:37:00",
        reason="manual",
        pc_error=None,
        pc_message=None,
        cloud_attempted=False,
        cloud_ok=None,
        cloud_error=None,
        cloud_message=None,
    ):
        return JournalEntry(
            started_at=started_at,
            reason=reason,
            files=[],
            pc_ok=(pc_error is None),
            pc_error=pc_error,
            pc_message=pc_message,
            cloud_attempted=cloud_attempted,
            cloud_ok=cloud_ok,
            cloud_error=cloud_error,
            cloud_message=cloud_message,
            completed=False,
            resolved=False,
        )

    def test_empty_returns_empty_string(self):
        self.assertEqual(format_pending_message([]), '')

    def test_single_entry_pc_error(self):
        """Одна запись, упал ПК: человекочитаемая причина + лог."""
        e = self._entry(
            started_at="2026-10-11T06:19:00",
            reason="manual",
            pc_error="empty_files",
            pc_message="no changes",
        )
        msg = format_pending_message([e])

        self.assertIn('11.10 06:19', msg)
        self.assertIn('вручную', msg)
        # Человекочитаемая причина, а не код
        self.assertIn('нечего архивировать', msg)
        self.assertNotIn('empty_files', msg)
        # Сырой message НЕ в сообщении
        self.assertNotIn('no changes', msg)
        # Путь к логу
        self.assertIn('.journal.log', msg)
        # Нет счётчика — запись одна
        self.assertNotIn('Ещё', msg)

    def test_single_entry_cloud_error(self):
        """ПК ок, облако упало: другая формулировка."""
        e = self._entry(
            pc_error=None,                # pc_ok=True
            cloud_attempted=True,
            cloud_ok=False,
            cloud_error="cloud_dir_missing",
            cloud_message="C:\\... not found",
        )
        msg = format_pending_message([e])

        self.assertIn('Архив создан на ПК', msg)
        self.assertIn('папка облака не найдена', msg)
        self.assertNotIn('cloud_dir_missing', msg)
        self.assertNotIn('not found', msg)

    def test_unknown_error_code_shown_as_is(self):
        """Незнакомая категория не переводится — fallback."""
        e = self._entry(pc_error="weird_code")
        msg = format_pending_message([e])
        self.assertIn('weird_code', msg)

    def test_none_error_code_uses_unknown_label(self):
        """pc_error=None при pc_ok=False → 'неизвестная ошибка'."""
        e = self._entry(pc_error=None)
        # форсим pc_ok=False
        e.pc_ok = False
        e.pc_error = None
        msg = format_pending_message([e])
        self.assertIn(ERROR_LABELS['unknown'], msg)

    def test_many_entries_shows_last_and_counter(self):
        """5 записей → показана последняя (свежая), счётчик '4'."""
        entries = [
            self._entry(
                started_at=f"2026-10-10T1{i}:00:00",
                pc_error="os_error",
            )
            for i in range(5)
        ]
        msg = format_pending_message(entries)

        # Показана свежая (14:00)
        self.assertIn('10.10 14:00', msg)
        # Старые НЕ показаны
        self.assertNotIn('10.10 10:00', msg)
        self.assertNotIn('10.10 11:00', msg)
        self.assertNotIn('10.10 12:00', msg)
        self.assertNotIn('10.10 13:00', msg)
        # Счётчик остальных
        self.assertIn('Ещё 4', msg)

    def test_two_entries_counter_one(self):
        """2 записи → счётчик '1'."""
        entries = [
            self._entry(started_at="2026-10-10T10:00:00", pc_error="os_error"),
            self._entry(started_at="2026-10-10T11:00:00", pc_error="os_error"),
        ]
        msg = format_pending_message(entries)
        self.assertIn('Ещё 1', msg)

    def test_reason_labels_ru(self):
        """reason переводится: manual/timer/close."""
        cases = [
            ('manual', 'вручную'),
            ('timer', 'по таймеру'),
            ('close', 'при закрытии'),
        ]
        for raw, label in cases:
            with self.subTest(reason=raw):
                e = self._entry(reason=raw, pc_error="os_error")
                msg = format_pending_message([e])
                self.assertIn(f', {label})', msg)

    def test_unknown_reason_shown_as_is(self):
        e = self._entry(reason="weird_reason", pc_error="os_error")
        msg = format_pending_message([e])
        self.assertIn(', weird_reason)', msg)

    def test_bad_iso_falls_back_to_raw(self):
        """Битый ISO не роняет функцию — показывается как есть."""
        e = self._entry(started_at="not-a-date", pc_error="os_error")
        msg = format_pending_message([e])
        self.assertIn('not-a-date', msg)

    def test_log_path_in_message(self):
        """В сообщении есть относительный путь к логу."""
        e = self._entry(pc_error="os_error")
        msg = format_pending_message([e])
        self.assertIn(f'{ARCHIVES_DIRNAME}/{JOURNAL_LOG_FILENAME}', msg)


class TestLogFailure(unittest.TestCase):
    """Тесты log_failure — запись подробностей в .journal.log."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _log_path(self):
        return self.root / ARCHIVES_DIRNAME / JOURNAL_LOG_FILENAME

    def _entry(self, started_at="2026-10-10T18:37:00"):
        return JournalEntry(
            started_at=started_at,
            reason="manual",
            files=[{"rel_path": "a.py", "status": "M"}],
            pc_ok=False,
            pc_error="os_error",
            pc_message="[Errno 13] Permission denied",
            completed=False,
        )

    def test_creates_log_file(self):
        self.assertFalse(self._log_path().exists())
        log_failure(self.root, self._entry())
        self.assertTrue(self._log_path().is_file())

    def test_log_contains_raw_details(self):
        """Лог содержит машиночитаемые коды и сырые message."""
        log_failure(self.root, self._entry())
        text = self._log_path().read_text(encoding="utf-8")

        self.assertIn('os_error', text)
        self.assertIn('Permission denied', text)
        self.assertIn('a.py', text)
        self.assertIn('started_at: 2026-10-10T18:37:00', text)
        self.assertIn('reason: manual', text)

    def test_appends_two_entries(self):
        """Два вызова — две записи в файле (append, не перезапись)."""
        log_failure(self.root, self._entry("2026-10-10T10:00:00"))
        log_failure(self.root, self._entry("2026-10-10T11:00:00"))
        text = self._log_path().read_text(encoding="utf-8")

        self.assertIn('2026-10-10T10:00:00', text)
        self.assertIn('2026-10-10T11:00:00', text)

    def test_cloud_fields_in_log(self):
        """Если облако упало — его поля тоже в логе."""
        e = self._entry()
        e.cloud_attempted = True
        e.cloud_ok = False
        e.cloud_error = "cloud_dir_missing"
        e.cloud_message = "no such dir"
        log_failure(self.root, e)

        text = self._log_path().read_text(encoding="utf-8")
        self.assertIn('cloud_error: cloud_dir_missing', text)
        self.assertIn('cloud_message: no such dir', text)

    def test_does_not_crash_on_bad_path(self):
        """Недоступный путь — не роняет функцию."""
        # 'root' = файл, а не папка → mkdir родителя упадёт
        bad_root = self.root / "file.txt"
        bad_root.write_text("x", encoding="utf-8")
        # Не должно бросить
        log_failure(bad_root, self._entry())

    def test_no_files_detail_section_when_empty(self):
        """Если files пуст — секция 'files detail:' не пишется."""
        e = self._entry()
        e.files = []
        log_failure(self.root, e)
        text = self._log_path().read_text(encoding="utf-8")
        self.assertNotIn('files detail:', text)


if __name__ == "__main__":
    unittest.main()