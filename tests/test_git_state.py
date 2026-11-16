# -*- coding: utf-8 -*-
"""Тесты core.git_state: диагностика состояния git-репозитория.

Каждый тест работает на своём временном репозитории в tempdir,
чтобы не зависеть от состояния NGA. git-команды — через
run_command (как в самом модуле), с cwd=repo.
"""

import os
import shutil
import tempfile
import unittest

from core.git_state import (
    conflicted_files,
    has_changes,
    in_progress_operation,
    is_detached_head,
)
from core.shell_ops import run_command


def _git(args, cwd):
    return run_command(['git'] + list(args), cwd=cwd)


class GitStateTestBase(unittest.TestCase):
    """Общая обвязка: временный репо с одним коммитом."""

    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix='nga_git_state_')
        _git(['init', '-q'], self.repo)
        _git(['config', 'user.email', 'test@example.com'], self.repo)
        _git(['config', 'user.name', 'Test'], self.repo)
        # Первый коммит, чтобы HEAD существовал.
        with open(os.path.join(self.repo, 'a.txt'), 'w', encoding='utf-8') as f:
            f.write('one\n')
        _git(['add', 'a.txt'], self.repo)
        _git(['commit', '-q', '-m', 'init'], self.repo)

    def tearDown(self):
        shutil.rmtree(self.repo, ignore_errors=True)


class TestIsDetachedHead(GitStateTestBase):
    def test_on_branch(self):
        self.assertFalse(is_detached_head(cwd=self.repo))

    def test_detached(self):
        head = _git(['rev-parse', 'HEAD'], self.repo)['stdout'].strip()
        _git(['checkout', '-q', head], self.repo)
        self.assertTrue(is_detached_head(cwd=self.repo))


class TestInProgressOperation(GitStateTestBase):
    def test_none(self):
        self.assertIsNone(in_progress_operation(cwd=self.repo))

    def test_merge_marker(self):
        # Подкладываем MERGE_HEAD — этого достаточно для определения.
        head = _git(['rev-parse', 'HEAD'], self.repo)['stdout'].strip()
        with open(os.path.join(self.repo, '.git', 'MERGE_HEAD'), 'w',
                  encoding='utf-8') as f:
            f.write(head + '\n')
        self.assertEqual(in_progress_operation(cwd=self.repo), 'merge')

    def test_cherry_pick_marker(self):
        head = _git(['rev-parse', 'HEAD'], self.repo)['stdout'].strip()
        with open(os.path.join(self.repo, '.git', 'CHERRY_PICK_HEAD'), 'w',
                  encoding='utf-8') as f:
            f.write(head + '\n')
        self.assertEqual(in_progress_operation(cwd=self.repo), 'cherry-pick')


class TestConflictedFiles(GitStateTestBase):
    def test_no_conflicts(self):
        self.assertEqual(conflicted_files(cwd=self.repo), [])

    def test_real_conflict(self):
        # Ветка b меняет a.txt, master тоже — при merge будет конфликт.
        _git(['checkout', '-q', '-b', 'b'], self.repo)
        with open(os.path.join(self.repo, 'a.txt'), 'w', encoding='utf-8') as f:
            f.write('from-b\n')
        _git(['commit', '-q', '-am', 'b'], self.repo)

        _git(['checkout', '-q', 'master'], self.repo)
        with open(os.path.join(self.repo, 'a.txt'), 'w', encoding='utf-8') as f:
            f.write('from-master\n')
        _git(['commit', '-q', '-am', 'master'], self.repo)

        # merge ожидаемо падает с конфликтом — код возврата не 0.
        _git(['merge', '--no-edit', 'b'], self.repo)

        self.assertEqual(conflicted_files(cwd=self.repo), ['a.txt'])
        self.assertEqual(in_progress_operation(cwd=self.repo), 'merge')


class TestHasChanges(GitStateTestBase):
    def test_clean(self):
        self.assertFalse(has_changes(cwd=self.repo))

    def test_untracked(self):
        with open(os.path.join(self.repo, 'new.txt'), 'w', encoding='utf-8') as f:
            f.write('x\n')
        self.assertTrue(has_changes(cwd=self.repo))

    def test_modified(self):
        with open(os.path.join(self.repo, 'a.txt'), 'w', encoding='utf-8') as f:
            f.write('changed\n')
        self.assertTrue(has_changes(cwd=self.repo))


if __name__ == '__main__':
    unittest.main()