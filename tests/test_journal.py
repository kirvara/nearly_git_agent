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
    JOURNAL_FILENAME,
    JournalEntry,
    append_failure,
    clear_journal,
    load_journal,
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


class TestPendingEntries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_incomplete(self):
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual", files=[], completed=False,
            ),
            JournalEntry(
                started_at="2026-10-10T11:00:00",
                reason="manual", files=[], completed=True,
            ),
        ])
        pending = pending_entries(self.root)
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].started_at, "2026-10-10T10:00:00")

    def test_empty_when_all_complete(self):
        save_journal(self.root, [
            JournalEntry(
                started_at="2026-10-10T10:00:00",
                reason="manual", files=[], completed=True,
            ),
        ])
        self.assertEqual(pending_entries(self.root), [])


if __name__ == "__main__":
    unittest.main()