"""Тесты для core/files.py.

По образцу tests/test_single_instance.py: временная директория,
реальная ФС там, где это дёшево; моки только для git и scandir.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# делаем core импортируемым при запуске из корня проекта
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.files import (  # noqa: E402
    IGNORED_DIRS,
    IGNORED_PATTERNS,
    ChangedFile,
    DirEntry,
    FileSystemExplorer,
    get_changed_files,
    is_ignored_dir,
    is_ignored_path,
)


class TestIsIgnoredDir(unittest.TestCase):
    def test_known_dirs(self):
        for name in (".git", "__pycache__", ".venv", "venv", "env",
                     ".idea", ".vscode", "node_modules", "archives", "backups",
                     ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox"):
            self.assertTrue(is_ignored_dir(name), name)

    def test_unknown_dirs(self):
        for name in ("core", "ui", "tests", "docs", "src", "my.gitconfig"):
            self.assertFalse(is_ignored_dir(name), name)

    def test_case_sensitive(self):
        # .GIT — не то же самое, что .git (на Windows ФС регистронезависима,
        # но константа — точное совпадение)
        self.assertFalse(is_ignored_dir(".GIT"))


class TestIsIgnoredPath(unittest.TestCase):
    def test_empty(self):
        self.assertFalse(is_ignored_path(""))

    def test_plain_file(self):
        self.assertFalse(is_ignored_path("main.py"))
        self.assertFalse(is_ignored_path("core/files.py"))

    def test_ignored_dir_in_middle(self):
        self.assertTrue(is_ignored_path(".git/config"))
        self.assertTrue(is_ignored_path("core/__pycache__/files.cpython-311.pyc"))
        self.assertTrue(is_ignored_path("archives/delta-2026.zip"))

    def test_ignored_dir_as_last_segment(self):
        self.assertTrue(is_ignored_path(".git"))
        self.assertTrue(is_ignored_path("core/.venv"))

    def test_ignored_patterns(self):
        self.assertTrue(is_ignored_path("core/files.pyc"))
        self.assertTrue(is_ignored_path("logs/app.log"))
        self.assertTrue(is_ignored_path("Thumbs.db"))
        self.assertTrue(is_ignored_path(".DS_Store"))

    def test_not_matching_patterns(self):
        # '*.pyc' не должен матчить '.pyc' внутри имени без точки-разделителя
        self.assertFalse(is_ignored_path("core/files.py"))
        self.assertFalse(is_ignored_path("my.gitconfig"))  # не .git
        self.assertFalse(is_ignored_path("logs/app.log.txt"))  # не *.log


class TestFileSystemExplorer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.explorer = FileSystemExplorer(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _touch(self, rel: str, content: str = ""):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def test_empty_dir(self):
        self.assertEqual(self.explorer.list_dir(""), [])

    def test_nonexistent_dir(self):
        self.assertEqual(self.explorer.list_dir("nope"), [])

    def test_file_as_dir(self):
        self._touch("main.py")
        self.assertEqual(self.explorer.list_dir("main.py"), [])

    def test_sorting_dirs_first_then_files(self):
        self._touch("b.txt")
        self._touch("a.txt")
        self._touch("zeta/inner.txt")
        self._touch("alpha/inner.txt")

        entries = self.explorer.list_dir("")
        names = [e.name for e in entries]
        self.assertEqual(names, ["alpha", "zeta", "a.txt", "b.txt"])

    def test_case_insensitive_sorting(self):
        self._touch("Beta.txt")
        self._touch("alpha.txt")
        self._touch("Gamma.txt")
        entries = self.explorer.list_dir("")
        names = [e.name for e in entries]
        self.assertEqual(names, ["alpha.txt", "Beta.txt", "Gamma.txt"])

    def test_direntry_fields(self):
        self._touch("sub/inside.txt", "hello")
        entries = self.explorer.list_dir("")
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertIsInstance(e, DirEntry)
        self.assertEqual(e.name, "sub")
        self.assertEqual(e.rel_path, "sub")
        self.assertTrue(e.is_dir)
        self.assertEqual(e.size, 0)
        self.assertGreater(e.mtime, 0)

    def test_file_size_and_rel_path(self):
        self._touch("data.txt", "12345")
        entries = self.explorer.list_dir("")
        e = entries[0]
        self.assertEqual(e.rel_path, "data.txt")
        self.assertFalse(e.is_dir)
        self.assertEqual(e.size, 5)

    def test_nested_list_dir(self):
        self._touch("sub/a.txt")
        self._touch("sub/b.txt")
        entries = self.explorer.list_dir("sub")
        names = [e.name for e in entries]
        self.assertEqual(names, ["a.txt", "b.txt"])
        self.assertEqual(entries[0].rel_path, "sub/a.txt")

    def test_ignored_dirs_hidden(self):
        self._touch(".git/config")
        self._touch("__pycache__/x.pyc")
        self._touch("archives/old.zip")
        self._touch("keep.txt")
        names = [e.name for e in self.explorer.list_dir("")]
        self.assertEqual(names, ["keep.txt"])

    def test_ignored_patterns_hidden(self):
        self._touch("a.pyc")
        self._touch("Thumbs.db")
        self._touch("real.py")
        names = [e.name for e in self.explorer.list_dir("")]
        self.assertEqual(names, ["real.py"])

    def test_list_dir_does_not_recurse(self):
        self._touch("sub/inner/deep.txt")
        entries = self.explorer.list_dir("")
        self.assertEqual([e.name for e in entries], ["sub"])
        # внутри sub — только 'inner', без 'deep.txt'
        inner = self.explorer.list_dir("sub")
        self.assertEqual([e.name for e in inner], ["inner"])

    def test_cache_hit(self):
        self._touch("a.txt")
        with mock.patch("core.files.os.scandir",
                        wraps=os.scandir) as spy:
            self.explorer.list_dir("")
            self.explorer.list_dir("")
        # scandir вызван один раз: второй вызов — из кэша
        self.assertEqual(spy.call_count, 1)

    def test_cache_invalidate(self):
        self._touch("a.txt")
        with mock.patch("core.files.os.scandir",
                        wraps=os.scandir) as spy:
            self.explorer.list_dir("")
            self.explorer.invalidate("")
            self.explorer.list_dir("")
        self.assertEqual(spy.call_count, 2)

    def test_cache_invalidate_all(self):
        self._touch("a.txt")
        self._touch("sub/b.txt")
        self.explorer.list_dir("")
        self.explorer.list_dir("sub")
        self.explorer.invalidate()  # целиком
        with mock.patch("core.files.os.scandir",
                        wraps=os.scandir) as spy:
            self.explorer.list_dir("")
            self.explorer.list_dir("sub")
        self.assertEqual(spy.call_count, 2)

    def test_cache_returns_copy(self):
        self._touch("a.txt")
        first = self.explorer.list_dir("")
        first.append("garbage")
        second = self.explorer.list_dir("")
        self.assertEqual(len(second), 1)
        self.assertIsInstance(second[0], DirEntry)

    def test_backslash_in_rel_path(self):
        self._touch("sub/a.txt")
        entries = self.explorer.list_dir("sub\\")  # Windows-стиль
        self.assertEqual([e.name for e in entries], ["a.txt"])

    def test_permission_error_does_not_raise(self):
        # Если scandir кидает PermissionError — возвращаем пустой список
        with mock.patch("core.files.os.scandir",
                        side_effect=PermissionError("denied")):
            self.assertEqual(self.explorer.list_dir(""), [])

    def test_oserror_does_not_raise(self):
        with mock.patch("core.files.os.scandir",
                        side_effect=OSError("boom")):
            self.assertEqual(self.explorer.list_dir(""), [])


class TestGetChangedFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _git(self, *args):
        subprocess.run(["git", *args], cwd=self.root,
                       capture_output=True, check=True)

    def _init_repo(self):
        try:
            self._git("init", "-q")
            self._git("config", "user.email", "test@example.com")
            self._git("config", "user.name", "Test")
        except (FileNotFoundError, subprocess.CalledProcessError):
            self.skipTest("git недоступен")

    def test_not_a_repo_returns_none(self):
        # Временная папка без .git → None
        result = get_changed_files(self.root)
        self.assertIsNone(result)

    def test_clean_repo_returns_empty(self):
        self._init_repo()
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-q", "-m", "init")
        result = get_changed_files(self.root)
        self.assertEqual(result, [])

    def test_modified_file(self):
        self._init_repo()
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-q", "-m", "init")
        (self.root / "a.txt").write_text("y", encoding="utf-8")
        result = get_changed_files(self.root)
        self.assertIsNotNone(result)
        paths = [c.rel_path for c in result]
        self.assertIn("a.txt", paths)
        self.assertIsInstance(result[0], ChangedFile)

    def test_untracked_file(self):
        self._init_repo()
        (self.root / "new.txt").write_text("x", encoding="utf-8")
        result = get_changed_files(self.root)
        self.assertIsNotNone(result)
        paths = [c.rel_path for c in result]
        self.assertIn("new.txt", paths)

    def test_ignored_files_excluded(self):
        self._init_repo()
        (self.root / "__pycache__").mkdir()
        (self.root / "__pycache__" / "x.pyc").write_text("x", encoding="utf-8")
        (self.root / "real.py").write_text("x", encoding="utf-8")
        result = get_changed_files(self.root)
        paths = [c.rel_path for c in result]
        self.assertIn("real.py", paths)
        self.assertNotIn("__pycache__/x.pyc", paths)

    def test_git_not_found_returns_none(self):
        with mock.patch("core.files.subprocess.run",
                        side_effect=FileNotFoundError("no git")):
            self.assertIsNone(get_changed_files(self.root))


class TestConstants(unittest.TestCase):
    def test_ignored_dirs_is_frozenset(self):
        self.assertIsInstance(IGNORED_DIRS, frozenset)
        self.assertIn(".git", IGNORED_DIRS)
        self.assertIn("archives", IGNORED_DIRS)

    def test_ignored_patterns_is_tuple(self):
        self.assertIsInstance(IGNORED_PATTERNS, tuple)
        self.assertIn("*.pyc", IGNORED_PATTERNS)


if __name__ == "__main__":
    unittest.main()