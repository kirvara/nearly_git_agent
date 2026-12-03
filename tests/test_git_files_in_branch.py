"""Тесты get_files_in_branch: изменённые файлы ветки."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import get_files_in_branch


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


def _commit_file(path, name, content, message):
    (path / name).write_text(content, encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', message], path)


def _new_repo(path):
    path.mkdir(parents=True)
    _run(['git', 'init', '-b', 'master', str(path)], path)
    _run(['git', 'config', 'user.name', 'Test User'], path)
    _run(['git', 'config', 'user.email', 'test@example.com'], path)
    _commit_file(path, 'init.txt', 'init', 'feat(core): начальная точка')
    return path


class TestGetFilesInBranch(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _new_repo(Path(self._tmp.name) / 'repo')

    def tearDown(self):
        self._tmp.cleanup()

    def test_two_changed_files(self):
        # Два изменённых файла в ветке — возвращаются ровно они.
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit_file(self.repo, 'a.txt', '1', 'feat(git): первое')
        _commit_file(self.repo, 'b.txt', '2', 'feat(git): второе')
        files = get_files_in_branch('feat', cwd=str(self.repo))
        self.assertEqual(sorted(files), ['a.txt', 'b.txt'])

    def test_master_changes_not_included(self):
        # Изменения на master после ответвления не попадают в список.
        _run(['git', 'branch', 'feat'], self.repo)
        _commit_file(self.repo, 'm.txt', 'x', 'feat(core): на master')
        self.assertEqual(get_files_in_branch('feat', cwd=str(self.repo)), [])

    def test_no_changes_is_empty(self):
        _run(['git', 'branch', 'feat'], self.repo)
        self.assertEqual(get_files_in_branch('feat', cwd=str(self.repo)), [])

    def test_missing_branch_is_empty(self):
        self.assertEqual(
            get_files_in_branch('no-such', cwd=str(self.repo)), []
        )


if __name__ == '__main__':
    unittest.main()
