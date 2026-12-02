"""
Тесты get_all_branches: полный список веток репозитория.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

from core.git_ops import get_all_branches


class TestGetAllBranches(unittest.TestCase):
    """Тесты get_all_branches на временном репозитории."""

    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix='nga_all_branches_')
        self._run(['init', '-b', 'master'])
        self._run(['config', 'user.name', 'Test User'])
        self._run(['config', 'user.email', 'test@example.com'])
        self._commit('init')
        self._run(['switch', '-c', 'feat/a'])
        self._commit('feat a')
        self._run(['switch', 'master'])
        self._run(['switch', '-c', 'feat/b'])
        self._commit('feat b')
        self._run(['switch', 'master'])

    def tearDown(self):
        shutil.rmtree(self.repo, ignore_errors=True)

    def _run(self, args, cwd=None):
        result = subprocess.run(
            ['git', *args],  # ✅ исправлено
            cwd=cwd if cwd is not None else self.repo,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            self.fail('git {} failed: {}'.format(
                ' '.join(args), result.stderr.strip()))
        return result.stdout

    def _commit(self, message):
        path = os.path.join(self.repo, 'file.txt')
        with open(path, 'a', encoding='utf-8') as f:
            f.write(message + '\n')
        self._run(['add', '.'])
        self._run(['commit', '-m', message])

    def test_full_local_list(self):
        branches = get_all_branches(cwd=self.repo)
        names = {b['name'] for b in branches}
        self.assertEqual(names, {'master', 'feat/a', 'feat/b'})
        for b in branches:
            self.assertFalse(b['is_remote'])

    def test_current_flag(self):
        branches = {b['name']: b for b in get_all_branches(cwd=self.repo)}
        self.assertTrue(branches['master']['is_current'])
        self.assertFalse(branches['feat/a']['is_current'])
        self.assertFalse(branches['feat/b']['is_current'])

    def test_remote_branches_included(self):
        clone = tempfile.mkdtemp(prefix='nga_all_branches_clone_')
        self._run(['clone', self.repo, clone],
                  cwd=tempfile.gettempdir())
        try:
            branches = get_all_branches(cwd=clone)
            names = {b['name'] for b in branches}
            self.assertEqual(
                names,
                {'master', 'origin/master',
                 'origin/feat/a', 'origin/feat/b'})
            for b in branches:
                if b['name'] == 'master':
                    self.assertTrue(b['is_current'])
                    self.assertFalse(b['is_remote'])
                else:
                    self.assertFalse(b['is_current'])
                    self.assertTrue(b['is_remote'])
        finally:
            shutil.rmtree(clone, ignore_errors=True)

    def test_not_a_repo_returns_empty(self):
        empty = tempfile.mkdtemp(prefix='nga_no_repo_')
        try:
            self.assertEqual(get_all_branches(cwd=empty), [])
        finally:
            shutil.rmtree(empty, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
