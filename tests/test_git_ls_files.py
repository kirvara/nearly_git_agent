# -*- coding: utf-8 -*-
"""Тесты core.git_ops.git_ls_files.

Мок run_command, без реального репозитория.
"""

import unittest
from unittest.mock import patch

from core.git_ops import GIT_PREFIX, git_ls_files


def _ok(stdout=''):
    return {'success': True, 'stdout': stdout, 'stderr': '', 'returncode': 0}


def _fail(stderr='error'):
    return {'success': False, 'stdout': '', 'stderr': stderr, 'returncode': 1}


class TestGitLsFiles(unittest.TestCase):

    def test_success_returns_files(self):
        out = 'core/versioning.py\ntests/test_versioning.py\nui/gui.py\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)) as m:
            files = git_ls_files(cwd='/repo')

        self.assertEqual(files, [
            'core/versioning.py',
            'tests/test_versioning.py',
            'ui/gui.py',
        ])
        m.assert_called_once_with(GIT_PREFIX + ['ls-files'], cwd='/repo')

    def test_empty_output_returns_empty_list(self):
        with patch('core.git_ops._base.run_command', return_value=_ok('')):
            self.assertEqual(git_ls_files(), [])

    def test_failure_returns_empty_list(self):
        with patch('core.git_ops._base.run_command', return_value=_fail('fatal')):
            self.assertEqual(git_ls_files(), [])

    def test_skips_blank_lines(self):
        out = '\ncore/a.py\n\n\nui/b.py\n\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            files = git_ls_files()
        self.assertEqual(files, ['core/a.py', 'ui/b.py'])

    def test_strips_quotes_and_normalizes_backslashes(self):
        out = '"core\\a.py"\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            files = git_ls_files()
        self.assertEqual(files, ['core/a.py'])

    def test_cwd_defaults_to_none(self):
        with patch('core.git_ops._base.run_command', return_value=_ok('a.py\n')) as m:
            git_ls_files()
        m.assert_called_once_with(GIT_PREFIX + ['ls-files'], cwd=None)


if __name__ == '__main__':
    unittest.main()
