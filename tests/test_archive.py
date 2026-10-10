"""Тесты для core/archive.py.

Временная директория на каждый тест, реальные файлы на диске,
zipfile читаем настоящий. Git не требуется — ChangedFile
создаём вручную.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.archive import (  # noqa: E402
    ARCHIVES_DIRNAME,
    MANIFEST_NAME,
    ArchiveReason,
    Archiver,
    collect_changed_files,
    copy_to_cloud,
    should_archive,
)
from core.files import ChangedFile  # noqa: E402


class TestArchiveReason(unittest.TestCase):
    def test_values(self):
        self.assertEqual(ArchiveReason.TIMER.value, "timer")
        self.assertEqual(ArchiveReason.CLOSE.value, "close")
        self.assertEqual(ArchiveReason.MANUAL.value, "manual")
        self.assertEqual(ArchiveReason.CLOSE_NO_ARCHIVE.value, "close_no_archive")

    def test_is_str(self):
        # чтобы json.dumps работал без обёрток
        self.assertIsInstance(ArchiveReason.TIMER, str)


class TestCreateDeltaArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.archiver = Archiver(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _touch(self, rel: str, content: str = "x"):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def test_empty_files_returns_error(self):
        result = self.archiver.create_delta_archive([], ArchiveReason.MANUAL)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "empty_files")
        self.assertIsNone(result.path)
        self.assertIsNotNone(result.message)

    def test_creates_zip_and_dir(self):
        self._touch("a.txt")
        result = self.archiver.create_delta_archive(
            [ChangedFile(status="M", rel_path="a.txt")],
            ArchiveReason.MANUAL,
        )
        self.assertTrue(result.ok)
        self.assertIsNone(result.error)
        self.assertTrue(result.path.exists())
        self.assertEqual(result.path.parent.name, ARCHIVES_DIRNAME)
        self.assertTrue(result.path.name.startswith("delta-"))
        self.assertTrue(result.path.name.endswith(".zip"))

    def test_archive_contains_file(self):
        self._touch("a.txt", "hello")
        result = self.archiver.create_delta_archive(
            [ChangedFile(status="M", rel_path="a.txt")],
            ArchiveReason.MANUAL,
        )
        with zipfile.ZipFile(result.path) as zf:
            names = zf.namelist()
            self.assertIn("a.txt", names)
            self.assertEqual(zf.read("a.txt").decode("utf-8"), "hello")

    def test_manifest_inside_archive(self):
        self._touch("a.txt", "hello")
        result = self.archiver.create_delta_archive(
            [ChangedFile(status="M", rel_path="a.txt")],
            ArchiveReason.TIMER,
        )
        with zipfile.ZipFile(result.path) as zf:
            self.assertIn(MANIFEST_NAME, zf.namelist())
            manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))

        self.assertEqual(manifest["reason"], "timer")
        self.assertEqual(manifest["files_count"], 1)
        self.assertEqual(len(manifest["files"]), 1)
        self.assertEqual(manifest["files"][0]["path"], "a.txt")
        self.assertEqual(manifest["files"][0]["size"], 5)
        self.assertEqual(manifest["files"][0]["status"], "M")
        self.assertIn("timestamp", manifest)

    def test_multiple_files(self):
        self._touch("a.txt", "1")
        self._touch("sub/b.txt", "22")
        result = self.archiver.create_delta_archive(
            [
                ChangedFile(status="M", rel_path="a.txt"),
                ChangedFile(status="??", rel_path="sub/b.txt"),
            ],
            ArchiveReason.MANUAL,
        )
        with zipfile.ZipFile(result.path) as zf:
            names = set(zf.namelist())
            self.assertIn("a.txt", names)
            self.assertIn("sub/b.txt", names)
            manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
        self.assertEqual(manifest["files_count"], 2)

    def test_missing_file_recorded_but_not_zipped(self):
        # Файл удалён: в архив не попадает, но в манифесте есть с size=None
        self._touch("keep.txt", "x")
        result = self.archiver.create_delta_archive(
            [
                ChangedFile(status="M", rel_path="keep.txt"),
                ChangedFile(status="D", rel_path="deleted.txt"),
            ],
            ArchiveReason.MANUAL,
        )
        with zipfile.ZipFile(result.path) as zf:
            names = zf.namelist()
            manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))

        self.assertNotIn("deleted.txt", names)
        self.assertEqual(manifest["files_count"], 1)
        paths = {f["path"]: f for f in manifest["files"]}
        self.assertIn("deleted.txt", paths)
        self.assertIsNone(paths["deleted.txt"]["size"])
        self.assertEqual(paths["deleted.txt"]["status"], "D")

    def test_unicode_filename(self):
        self._touch("файл.txt", "тест")
        result = self.archiver.create_delta_archive(
            [ChangedFile(status="??", rel_path="файл.txt")],
            ArchiveReason.MANUAL,
        )
        with zipfile.ZipFile(result.path) as zf:
            manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
        self.assertEqual(manifest["files"][0]["path"], "файл.txt")

    def test_explicit_now_used_in_name(self):
        self._touch("a.txt")
        fixed = datetime(2026, 10, 10, 8, 15, 30)
        result = self.archiver.create_delta_archive(
            [ChangedFile(status="M", rel_path="a.txt")],
            ArchiveReason.MANUAL,
            now=fixed,
        )
        self.assertIn("2026-10-10_081530", result.path.name)

    def test_creates_archives_dir_if_missing(self):
        self._touch("a.txt")
        self.assertFalse((self.root / ARCHIVES_DIRNAME).exists())
        self.archiver.create_delta_archive(
            [ChangedFile(status="M", rel_path="a.txt")],
            ArchiveReason.MANUAL,
        )
        self.assertTrue((self.root / ARCHIVES_DIRNAME).is_dir())

    def test_os_error_returns_result(self):
        """OSError при записи архива → error='os_error'."""
        self._touch("a.txt")
        with patch("core.archive.zipfile.ZipFile",
                   side_effect=OSError("disk full")):
            result = self.archiver.create_delta_archive(
                [ChangedFile(status="M", rel_path="a.txt")],
                ArchiveReason.MANUAL,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "os_error")
        self.assertIn("disk full", result.message)

    def test_os_error_on_mkdir(self):
        """OSError при создании папки archives → error='os_error'."""
        self._touch("a.txt")
        with patch("core.archive.Path.mkdir",
                   side_effect=OSError("permission denied")):
            result = self.archiver.create_delta_archive(
                [ChangedFile(status="M", rel_path="a.txt")],
                ArchiveReason.MANUAL,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "os_error")


class TestPruneArchives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.archiver = Archiver(self.root)
        self.archives_dir = self.root / ARCHIVES_DIRNAME
        self.archives_dir.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _make_archive(self, name: str):
        (self.archives_dir / name).write_bytes(b"PK")

    def test_negative_keep_raises(self):
        with self.assertRaises(ValueError):
            self.archiver.prune_archives(-1)

    def test_no_archives_dir(self):
        self.archives_dir.rmdir()
        self.assertEqual(self.archiver.prune_archives(5), 0)

    def test_fewer_than_keep(self):
        self._make_archive("delta-2026-10-01_100000.zip")
        self._make_archive("delta-2026-10-02_100000.zip")
        self.assertEqual(self.archiver.prune_archives(5), 0)
        self.assertEqual(len(list(self.archives_dir.glob("*.zip"))), 2)

    def test_removes_oldest_by_name(self):
        names = [
            "delta-2026-10-01_100000.zip",
            "delta-2026-10-02_100000.zip",
            "delta-2026-10-03_100000.zip",
            "delta-2026-10-04_100000.zip",
            "delta-2026-10-05_100000.zip",
        ]
        for n in names:
            self._make_archive(n)
        removed = self.archiver.prune_archives(2)
        self.assertEqual(removed, 3)
        remaining = sorted(p.name for p in self.archives_dir.glob("*.zip"))
        self.assertEqual(remaining, [
            "delta-2026-10-04_100000.zip",
            "delta-2026-10-05_100000.zip",
        ])

    def test_keep_zero_removes_all(self):
        self._make_archive("delta-2026-10-01_100000.zip")
        self._make_archive("delta-2026-10-02_100000.zip")
        removed = self.archiver.prune_archives(0)
        self.assertEqual(removed, 2)
        self.assertEqual(len(list(self.archives_dir.glob("*.zip"))), 0)

    def test_ignores_non_zip(self):
        self._make_archive("delta-2026-10-01_100000.zip")
        (self.archives_dir / "notes.txt").write_text("hi", encoding="utf-8")
        removed = self.archiver.prune_archives(0)
        self.assertEqual(removed, 1)
        self.assertTrue((self.archives_dir / "notes.txt").exists())


class TestPruneArchivesFull(unittest.TestCase):
    """prune_archives не должен трогать full-*.zip."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.archiver = Archiver(self.root)
        self.archives_dir = self.root / ARCHIVES_DIRNAME
        self.archives_dir.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _make_archive(self, name: str):
        (self.archives_dir / name).write_bytes(b"PK")

    def test_full_archives_not_touched(self):
        """keep_count=1 — удаляются только старые delta, full целы."""
        self._make_archive("delta-2026-10-01_100000.zip")
        self._make_archive("delta-2026-10-02_100000.zip")
        self._make_archive("delta-2026-10-03_100000.zip")
        self._make_archive("full-2026-10-01_100000.zip")
        self._make_archive("full-2026-10-02_100000.zip")

        removed = self.archiver.prune_archives(1)
        self.assertEqual(removed, 2)

        remaining = sorted(p.name for p in self.archives_dir.glob("*.zip"))
        self.assertEqual(remaining, [
            "delta-2026-10-03_100000.zip",
            "full-2026-10-01_100000.zip",
            "full-2026-10-02_100000.zip",
        ])

    def test_keep_zero_keeps_full(self):
        """keep_count=0 — все delta удалены, все full целы."""
        self._make_archive("delta-2026-10-01_100000.zip")
        self._make_archive("delta-2026-10-02_100000.zip")
        self._make_archive("full-2026-10-01_100000.zip")

        removed = self.archiver.prune_archives(0)
        self.assertEqual(removed, 2)

        remaining = sorted(p.name for p in self.archives_dir.glob("*.zip"))
        self.assertEqual(remaining, ["full-2026-10-01_100000.zip"])

    def test_only_full_archives_removed_zero(self):
        """Только full-архивы в папке — prune ничего не удаляет."""
        self._make_archive("full-2026-10-01_100000.zip")
        self._make_archive("full-2026-10-02_100000.zip")

        removed = self.archiver.prune_archives(0)
        self.assertEqual(removed, 0)

        remaining = sorted(p.name for p in self.archives_dir.glob("*.zip"))
        self.assertEqual(remaining, [
            "full-2026-10-01_100000.zip",
            "full-2026-10-02_100000.zip",
        ])


class TestListArchives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.archiver = Archiver(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_empty(self):
        self.assertEqual(self.archiver.list_archives(), [])

    def test_sorted_newest_first(self):
        d = self.root / ARCHIVES_DIRNAME
        d.mkdir()
        for n in (
            "delta-2026-10-01_100000.zip",
            "delta-2026-10-03_100000.zip",
            "delta-2026-10-02_100000.zip",
        ):
            (d / n).write_bytes(b"PK")
        result = [p.name for p in self.archiver.list_archives()]
        self.assertEqual(result, [
            "delta-2026-10-03_100000.zip",
            "delta-2026-10-02_100000.zip",
            "delta-2026-10-01_100000.zip",
        ])


class TestCreateFullArchive(unittest.TestCase):
    def test_not_implemented(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            archiver = Archiver(tmp.name)
            with self.assertRaises(NotImplementedError):
                archiver.create_full_archive(ArchiveReason.MANUAL)
        finally:
            tmp.cleanup()


class TestCopyToCloud(unittest.TestCase):
    """Тесты copy_to_cloud()."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src_dir = self.root / "archives"
        self.src_dir.mkdir()
        self.cloud_dir = self.root / "cloud"
        self.cloud_dir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _make_archive(self, name: str = "delta-2026-10-10_120000.zip") -> Path:
        p = self.src_dir / name
        p.write_bytes(b"PK\x03\x04 fake zip")
        return p

    def test_success(self):
        """Успешное копирование: ok=True, путь в облаке, файл на месте."""
        src = self._make_archive()
        result = copy_to_cloud(src, self.cloud_dir)
        self.assertTrue(result.ok)
        self.assertIsNone(result.error)
        self.assertEqual(result.path, self.cloud_dir / src.name)
        self.assertTrue((self.cloud_dir / src.name).is_file())

    def test_source_missing(self):
        """Исходного архива нет — source_missing."""
        missing = self.src_dir / "delta-2026-10-10_999999.zip"
        result = copy_to_cloud(missing, self.cloud_dir)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "source_missing")
        self.assertIsNotNone(result.message)
        self.assertIn("не найден", result.message)

    def test_cloud_dir_missing(self):
        """Папки облака нет — cloud_dir_missing."""
        src = self._make_archive()
        nonexistent = self.root / "no_such_dir"
        result = copy_to_cloud(src, nonexistent)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "cloud_dir_missing")
        self.assertIn("не найдена", result.message)

    def test_os_error(self):
        """OSError при копировании — os_error."""
        src = self._make_archive()
        with patch("core.archive.shutil.copy2",
                   side_effect=OSError("disk full")):
            result = copy_to_cloud(src, self.cloud_dir)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "os_error")
        self.assertIn("disk full", result.message)

    def test_overwrites_existing(self):
        """Существующий файл в облаке перезаписывается молча."""
        src = self._make_archive()
        existing = self.cloud_dir / src.name
        existing.write_bytes(b"old content")

        result = copy_to_cloud(src, self.cloud_dir)
        self.assertTrue(result.ok)
        self.assertEqual(existing.read_bytes(), src.read_bytes())


class TestShouldArchive(unittest.TestCase):
    def _settings(self, **overrides):
        base = {
            "archive_enabled": True,
            "archive_interval_minutes": 60,
            "last_archive_time": 0,
        }
        base.update(overrides)
        return base

    def _files(self):
        return [ChangedFile(status="M", rel_path="a.txt")]

    def test_none_files_returns_none(self):
        self.assertIsNone(should_archive(None, self._settings()))

    def test_empty_files_returns_none(self):
        self.assertIsNone(should_archive([], self._settings()))

    def test_disabled_returns_none(self):
        result = should_archive(
            self._files(),
            self._settings(archive_enabled=False),
        )
        self.assertIsNone(result)

    def test_never_archived_fires_immediately(self):
        result = should_archive(
            self._files(),
            self._settings(last_archive_time=0),
        )
        self.assertEqual(result, ArchiveReason.TIMER)

    def test_interval_not_passed(self):
        now = datetime(2026, 10, 10, 12, 0, 0)
        last = (now - timedelta(minutes=30)).timestamp()
        result = should_archive(
            self._files(),
            self._settings(last_archive_time=last, archive_interval_minutes=60),
            now=now,
        )
        self.assertIsNone(result)

    def test_interval_passed(self):
        now = datetime(2026, 10, 10, 12, 0, 0)
        last = (now - timedelta(minutes=90)).timestamp()
        result = should_archive(
            self._files(),
            self._settings(last_archive_time=last, archive_interval_minutes=60),
            now=now,
        )
        self.assertEqual(result, ArchiveReason.TIMER)

    def test_interval_exactly_at_boundary(self):
        now = datetime(2026, 10, 10, 12, 0, 0)
        last = (now - timedelta(minutes=60)).timestamp()
        result = should_archive(
            self._files(),
            self._settings(last_archive_time=last, archive_interval_minutes=60),
            now=now,
        )
        self.assertEqual(result, ArchiveReason.TIMER)

    def test_missing_interval_uses_default(self):
        # Если ключа нет — берётся 60
        now = datetime(2026, 10, 10, 12, 0, 0)
        last = (now - timedelta(minutes=30)).timestamp()
        settings = {"archive_enabled": True, "last_archive_time": last}
        self.assertIsNone(should_archive(self._files(), settings, now=now))


class TestCollectChangedFiles(unittest.TestCase):
    def test_not_a_repo_returns_none(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            self.assertIsNone(collect_changed_files(tmp.name))
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()