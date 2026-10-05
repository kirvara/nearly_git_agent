# -*- coding: utf-8 -*-
"""
Тесты для модуля core.git_ops.
"""

import unittest
import os
import sys
import subprocess
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.git_ops import has_commits, get_last_commit_message, amend_commit_message


class TestGitOps(unittest.TestCase):
    """Тесты git-операций."""

    def setUp(self):
        """Создать временный git-репозиторий."""
        self.temp_dir = tempfile.mkdtemp(prefix='nga_git_test_')
        # Инициализировать git
        subprocess.run(
            ['git', 'init'],
            cwd=self.temp_dir,
            capture_output=True
        )
        subprocess.run(
            ['git', 'config', 'user.name', 'test'],
            cwd=self.temp_dir,
            capture_output=True
        )
        subprocess.run(
            ['git', 'config', 'user.email', 'test@test'],
            cwd=self.temp_dir,
            capture_output=True
        )

    def tearDown(self):
        """Удалить временный репозиторий."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_commit(self, message='test commit'):
        """Создать коммит в тестовом репозитории."""
        # Создать файл
        test_file = os.path.join(self.temp_dir, 'test.txt')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write('test')
        # git add
        subprocess.run(['git', 'add', 'test.txt'], cwd=self.temp_dir, capture_output=True)
        # git commit
        subprocess.run(
            ['git', 'commit', '-m', message],
            cwd=self.temp_dir,
            capture_output=True
        )

    def test_has_commits_empty_repo(self):
        """Пустой репозиторий — коммитов нет."""
        self.assertFalse(has_commits(cwd=self.temp_dir))

    def test_has_commits_with_commit(self):
        """После коммита has_commits возвращает True."""
        self._make_commit()
        self.assertTrue(has_commits(cwd=self.temp_dir))

    def test_get_last_commit_message_empty(self):
        """Пустой репозиторий — сообщение None."""
        self.assertIsNone(get_last_commit_message(cwd=self.temp_dir))

    def test_get_last_commit_message_exists(self):
        """После коммита сообщение возвращается."""
        self._make_commit('feat: test message')
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIsNotNone(msg)
        self.assertIn('test message', msg)

    def test_amend_commit_message(self):
        """Изменение сообщения последнего коммита."""
        self._make_commit('old message')
        result = amend_commit_message('new message', cwd=self.temp_dir)
        self.assertTrue(result['success'])
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIn('new message', msg)
        self.assertNotIn('old message', msg)

    def test_amend_empty_repo(self):
        """Amend в пустом репозитории возвращает ошибку."""
        result = amend_commit_message('new message', cwd=self.temp_dir)
        self.assertFalse(result['success'])
        self.assertIn('Нет коммитов', result['stderr'])


if __name__ == '__main__':
    unittest.main()