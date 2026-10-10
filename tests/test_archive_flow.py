# -*- coding: utf-8 -*-
"""Тесты для core/archive_flow.py.

Мокаем низкоуровневые операции (создание архива, копирование,
журнал), чтобы проверить логику оркестрации изолированно.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.archive import ArchiveReason, ArchiveResult, CloudCopyResult  # noqa: E402
from core.archive_flow import ArchiveFlowResult, run_archive_flow  # noqa: E402
from core.files import ChangedFile  # noqa: E402


class TestRunArchiveFlow(unittest.TestCase):
    """Тесты оркестрации архивации."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.files = [ChangedFile(status="M", rel_path="a.py")]
        self.now = datetime(2026, 10, 10, 19, 30, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def _settings(self, **overrides):
        base = {
            "cloud_enabled": False,
            "cloud_dir": str(self.root / "cloud"),
            "journal_max_entries": 20,
            "archive_prune_enabled": False,
            "archive_prune_keep": 20,
        }
        base.update(overrides)
        return base

    def _archive_ok(self, path=None):
        return ArchiveResult(
            ok=True,
            path=path or (self.root / "archives" / "delta-2026-10-10_193000.zip"),
        )

    def _archive_fail(self, error="os_error", message="disk full"):
        return ArchiveResult(ok=False, error=error, message=message)

    def _cloud_ok(self, path=None):
        return CloudCopyResult(
            ok=True,
            path=path or (self.root / "cloud" / "delta-2026-10-10_193000.zip"),
        )

    def _cloud_fail(self, error="os_error", message="copy failed"):
        return CloudCopyResult(ok=False, error=error, message=message)

    # ---- ветка empty ----

    def test_none_files_returns_empty(self):
        """files=None — stage='empty', журнал не тронут."""
        with patch("core.archive_flow.append_failure") as m_af, \
             patch("core.archive_flow.mark_resolved") as m_mr:
            result = run_archive_flow(
                self.root, None, ArchiveReason.MANUAL,
                self._settings(), now=self.now,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.stage, "empty")
        self.assertEqual(result.pc_error, "empty_files")
        self.assertFalse(result.journaled)
        m_af.assert_not_called()
        m_mr.assert_not_called()

    def test_empty_files_returns_empty(self):
        """files=[] — stage='empty', журнал не тронут."""
        with patch("core.archive_flow.append_failure") as m_af:
            result = run_archive_flow(
                self.root, [], ArchiveReason.MANUAL,
                self._settings(), now=self.now,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.stage, "empty")
        m_af.assert_not_called()

    # ---- ветка pc failure ----

    def test_pc_failure_journals_and_returns(self):
        """Архив упал — запись в журнал, stage='pc', облако не трогаем."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_fail(),
        ), \
             patch("core.archive_flow.copy_to_cloud") as m_cc, \
             patch("core.archive_flow.append_failure") as m_af, \
             patch("core.archive_flow.mark_resolved") as m_mr:
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(), now=self.now,
            )

        self.assertFalse(result.ok)
        self.assertEqual(result.stage, "pc")
        self.assertEqual(result.pc_error, "os_error")
        self.assertTrue(result.journaled)
        self.assertFalse(result.cloud_attempted)

        m_af.assert_called_once()
        entry = m_af.call_args[0][1]
        self.assertFalse(entry.pc_ok)
        self.assertEqual(entry.pc_error, "os_error")
        self.assertFalse(entry.cloud_attempted)

        m_cc.assert_not_called()
        m_mr.assert_not_called()

    # ---- ветка cloud failure ----

    def test_cloud_failure_journals_and_returns(self):
        """Диск ок, облако упало — stage='cloud', запись в журнал."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch("core.archive_flow.copy_to_cloud",
                   return_value=self._cloud_fail()), \
             patch("core.archive_flow.append_failure") as m_af, \
             patch("core.archive_flow.mark_resolved") as m_mr:
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(cloud_enabled=True), now=self.now,
            )

        self.assertFalse(result.ok)
        self.assertEqual(result.stage, "cloud")
        self.assertIsNotNone(result.archive_path)
        self.assertTrue(result.cloud_attempted)
        self.assertEqual(result.cloud_error, "os_error")
        self.assertTrue(result.journaled)

        m_af.assert_called_once()
        entry = m_af.call_args[0][1]
        self.assertTrue(entry.pc_ok)
        self.assertTrue(entry.cloud_attempted)
        self.assertFalse(entry.cloud_ok)
        self.assertEqual(entry.cloud_error, "os_error")

        m_mr.assert_not_called()

    def test_cloud_dir_empty_treated_as_failure(self):
        """cloud_enabled=True, но cloud_dir пустой — stage='cloud'."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch("core.archive_flow.copy_to_cloud") as m_cc, \
             patch("core.archive_flow.append_failure") as m_af:
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(cloud_enabled=True, cloud_dir=""),
                now=self.now,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.stage, "cloud")
        self.assertEqual(result.cloud_error, "cloud_dir_missing")
        m_cc.assert_not_called()
        m_af.assert_called_once()

    # ---- ветка успеха без облака ----

    def test_success_no_cloud_no_prune(self):
        """Диск ок, облако выключено — успех, mark_resolved вызван."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch("core.archive_flow.copy_to_cloud") as m_cc, \
             patch("core.archive_flow.append_failure") as m_af, \
             patch("core.archive_flow.mark_resolved",
                   return_value=2) as m_mr:
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(), now=self.now,
            )

        self.assertTrue(result.ok)
        self.assertEqual(result.stage, "done")
        self.assertFalse(result.cloud_attempted)
        self.assertIsNone(result.cloud_path)
        self.assertEqual(result.pruned, 0)
        self.assertEqual(result.resolved_count, 2)

        m_cc.assert_not_called()
        m_af.assert_not_called()
        m_mr.assert_called_once()

    # ---- ветка успеха с облаком ----

    def test_success_with_cloud(self):
        """Диск ок, облако ок — успех, cloud_path заполнен."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch("core.archive_flow.copy_to_cloud",
                   return_value=self._cloud_ok()) as m_cc, \
             patch("core.archive_flow.append_failure") as m_af, \
             patch("core.archive_flow.mark_resolved",
                   return_value=0) as m_mr:
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(cloud_enabled=True), now=self.now,
            )

        self.assertTrue(result.ok)
        self.assertEqual(result.stage, "done")
        self.assertTrue(result.cloud_attempted)
        self.assertIsNotNone(result.cloud_path)

        m_cc.assert_called_once()
        m_af.assert_not_called()
        m_mr.assert_called_once()

    # ---- ветка ротации ----

    def test_prune_called_when_enabled(self):
        """archive_prune_enabled=True → prune_archives вызван."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch.object(
                 __import__("core.archive", fromlist=["Archiver"]).Archiver,
                 "prune_archives",
                 return_value=3,
             ) as m_prune, \
             patch("core.archive_flow.mark_resolved", return_value=0):
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(
                    archive_prune_enabled=True,
                    archive_prune_keep=5,
                ),
                now=self.now,
            )

        self.assertTrue(result.ok)
        self.assertEqual(result.pruned, 3)
        m_prune.assert_called_once_with(5)

    def test_prune_not_called_when_disabled(self):
        """archive_prune_enabled=False → prune_archives не вызван."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_ok(),
        ), \
             patch.object(
                 __import__("core.archive", fromlist=["Archiver"]).Archiver,
                 "prune_archives",
             ) as m_prune, \
             patch("core.archive_flow.mark_resolved", return_value=0):
            result = run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(archive_prune_enabled=False), now=self.now,
            )
        self.assertEqual(result.pruned, 0)
        m_prune.assert_not_called()

    # ---- запись в журнал: лимит ----

    def test_journal_uses_max_entries_from_settings(self):
        """journal_max_entries из настроек передаётся в append_failure."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_fail(),
        ), \
             patch("core.archive_flow.append_failure") as m_af:
            run_archive_flow(
                self.root, self.files, ArchiveReason.MANUAL,
                self._settings(journal_max_entries=5), now=self.now,
            )
        # append_failure(project_root, entry, max_entries)
        self.assertEqual(m_af.call_args[0][2], 5)

    def test_journal_reason_recorded(self):
        """reason в записи журнала соответствует ArchiveReason."""
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_fail(),
        ), \
             patch("core.archive_flow.append_failure") as m_af:
            run_archive_flow(
                self.root, self.files, ArchiveReason.TIMER,
                self._settings(), now=self.now,
            )
        entry = m_af.call_args[0][1]
        self.assertEqual(entry.reason, "timer")

    def test_journal_files_serialized(self):
        """files в записи журнала — список словарей rel_path/status."""
        files = [
            ChangedFile(status="M", rel_path="a.py"),
            ChangedFile(status="??", rel_path="b.py"),
        ]
        with patch.object(
            __import__("core.archive", fromlist=["Archiver"]).Archiver,
            "create_delta_archive",
            return_value=self._archive_fail(),
        ), \
             patch("core.archive_flow.append_failure") as m_af:
            run_archive_flow(
                self.root, files, ArchiveReason.MANUAL,
                self._settings(), now=self.now,
            )
        entry = m_af.call_args[0][1]
        self.assertEqual(entry.files, [
            {"rel_path": "a.py", "status": "M"},
            {"rel_path": "b.py", "status": "??"},
        ])


if __name__ == "__main__":
    unittest.main()