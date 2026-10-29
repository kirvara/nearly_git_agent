# -*- coding: utf-8 -*-
"""Тесты core.git_ops.git_show_file.

Мок run_command, без реального репозитория.
"""

import unittest
from unittest.mock import patch

from core.git_ops import git_show_file


def _ok(stdout=''):
    return {'success': True, 'stdout': stdout, 'stderr': '', 'returncode': 0}


def _fail(stderr='error'):
    return {'success': False, 'stdout': '', 'stderr': stderr, 'returncode': 1}


class TestGitShowFile(unittest.TestCase):

    def test_success_returns_content(self):
        with patch('core.git_ops.run_command', return_value=_ok('print(1)\n')) as m:
            result = git_show_file('HEAD', 'a.py', cwd='/repo')

        self.assertTrue(result['success'])
        self.assertEqual(result['content'], 'print(1)\n')
        m.assert_called_once_with(
            ['git', 'show', 'HEAD:a.py'], cwd='/repo'
        )

    def test_success_with_rev_with_tilde(self):
        with patch('core.git_ops.run_command', return_value=_ok('x')) as m:
            result = git_show_file('HEAD~1', 'dir/b.md', cwd='/repo')

        self.assertEqual(result['content'], 'x')
        m.assert_called_once_with(
            ['git', 'show', 'HEAD~1:dir/b.md'], cwd='/repo'
        )

    def test_failure_returns_none_content(self):
        with patch('core.git_ops.run_command', return_value=_fail('fatal: path')):
            result = git_show_file('HEAD', 'missing.py', cwd='/repo')

        self.assertFalse(result['success'])
        self.assertIsNone(result['content'])

    def test_empty_file_returns_empty_string(self):
        # Пустой файл в ревизии — валидный случай, content == ''.
        with patch('core.git_ops.run_command', return_value=_ok('')):
            result = git_show_file('HEAD', 'empty.txt', cwd='/repo')

        self.assertTrue(result['success'])
        self.assertEqual(result['content'], '')

    def test_cwd_defaults_to_none(self):
        with patch('core.git_ops.run_command', return_value=_ok('x')) as m:
            git_show_file('HEAD', 'a.py')

        m.assert_called_once_with(
            ['git', 'show', 'HEAD:a.py'], cwd=None
        )


if __name__ == '__main__':
    unittest.main()