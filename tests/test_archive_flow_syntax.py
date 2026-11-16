"""Регресс: барьер синтаксиса блокирует дельта-архив (P1).

Модель вчерашнего случая: битый .py лежит в уже существующей
папке tests/ (она в git), новый файл untracked — git status
показывает файл, а не папку. Барьер должен поймать и заблокировать.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.archive import ArchiveReason
from core.archive_flow import do_archive_once


class ArchiveFlowSyntaxTest(unittest.TestCase):
    """do_archive_once не создаёт архив при синтаксических ошибках."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        # git init + base commit, чтобы get_changed_files работал
        subprocess.run(['git', 'init'], cwd=self.root,
                       capture_output=True, check=True)
        subprocess.run(['git', 'config', 'user.email', 't@t'],
                       cwd=self.root, capture_output=True, check=True)
        subprocess.run(['git', 'config', 'user.name', 't'],
                       cwd=self.root, capture_output=True, check=True)
        (self.root / 'good.py').write_bytes(b'x = 1\n')
        # tests/ уже существует и закоммичена — как в реальном проекте
        (self.root / 'tests').mkdir()
        (self.root / 'tests' / '__init__.py').write_bytes(b'')
        subprocess.run(['git', 'add', '.'], cwd=self.root,
                       capture_output=True, check=True)
        subprocess.run(['git', 'commit', '-m', 'init'], cwd=self.root,
                       capture_output=True, check=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_broken_file_blocks_archive(self):
        # Новый битый .py в уже существующей tests/ (как вчерашний случай)
        (self.root / 'tests' / 'test_archive_bad.py').write_bytes(
            b'def f(:\n    return 1\n'
        )

        result = do_archive_once(
            self.root, {}, ArchiveReason.MANUAL,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.stage, 'syntax')
        self.assertIsNotNone(result.issues)
        rel_paths = [i.rel_path for i in result.issues]
        self.assertIn('tests/test_archive_bad.py', rel_paths)

        # Архив не создан
        archives = self.root / 'archives'
        if archives.is_dir():
            zips = list(archives.glob('delta-*.zip'))
            self.assertEqual(zips, [])

    def test_clean_file_creates_archive(self):
        (self.root / 'tests' / 'test_ok.py').write_bytes(b'y = 2\n')

        result = do_archive_once(
            self.root, {}, ArchiveReason.MANUAL,
        )

        self.assertTrue(result.ok, msg=f'stage={result.stage}, '
                          f'issues={result.issues}')
        self.assertEqual(result.stage, 'done')
        self.assertIsNotNone(result.archive_path)
        self.assertTrue(Path(result.archive_path).is_file())


if __name__ == '__main__':
    unittest.main()