"""Тесты git_branch_list: список локальных веток и признак текущей."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import git_branch_list


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


def _init_repo(path):
    _run(['git', 'init', '-b', 'master', str(path)], path)
    (path / 'a.txt').write_text('1', encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', 'init'], path)
    _run(['git', 'branch', 'feature'], path)


class TestGitBranchList(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        _init_repo(self.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def test_lists_all_local_branches(self):
        branches = git_branch_list(cwd=str(self.repo))
        names = sorted(b['name'] for b in branches)
        self.assertEqual(names, ['feature', 'master'])

    def test_current_flag_marks_checked_out_branch(self):
        by_name = {b['name']: b for b in git_branch_list(cwd=str(self.repo))}
        self.assertTrue(by_name['master']['is_current'])
        self.assertFalse(by_name['feature']['is_current'])

    def test_current_flag_moves_after_switch(self):
        _run(['git', 'switch', 'feature'], self.repo)
        by_name = {b['name']: b for b in git_branch_list(cwd=str(self.repo))}
        self.assertTrue(by_name['feature']['is_current'])
        self.assertFalse(by_name['master']['is_current'])

    def test_non_repo_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(git_branch_list(cwd=empty), [])


if __name__ == '__main__':
    unittest.main()
