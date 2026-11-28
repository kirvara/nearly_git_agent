# -*- coding: utf-8 -*-
"""Тесты core.git_ops.git_commit_files.

Мок run_command, без реального репозитория.
"""

import unittest
from unittest.mock import patch

from core.git_ops import GIT_PREFIX, git_commit_files


def _ok(stdout=''):
    return {'success': True, 'stdout': stdout, 'stderr': '', 'returncode': 0}


def _fail(stderr='error'):
    return {'success': False, 'stdout': '', 'stderr': stderr, 'returncode': 1}


class TestGitCommitFiles(unittest.TestCase):

    def test_success_returns_files(self):
        out = 'core/versioning.py\ntests/test_versioning.py\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)) as m:
            files = git_commit_files('abc123', cwd='/repo')

        self.assertEqual(files, ['core/versioning.py', 'tests/test_versioning.py'])
        m.assert_called_once_with(
            GIT_PREFIX + ['show', '--name-only', '--pretty=format:', 'abc123'],
            cwd='/repo',
        )

    def test_empty_output_returns_empty_list(self):
        with patch('core.git_ops._base.run_command', return_value=_ok('')):
            self.assertEqual(git_commit_files('abc123'), [])

    def test_failure_returns_empty_list(self):
        with patch('core.git_ops._base.run_command', return_value=_fail('fatal')):
            self.assertEqual(git_commit_files('abc123'), [])

    def test_skips_blank_lines(self):
        out = '\ncore/a.py\n\n\nui/b.py\n\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            files = git_commit_files('abc123')
        self.assertEqual(files, ['core/a.py', 'ui/b.py'])

    def test_strips_quotes_and_normalizes_backslashes(self):
        # git может вернуть путь в кавычках и с обратными слэшами.
        out = '"core\\a.py"\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            files = git_commit_files('abc123')
        self.assertEqual(files, ['core/a.py'])

    def test_cwd_defaults_to_none(self):
        with patch('core.git_ops._base.run_command', return_value=_ok('a.py\n')) as m:
            git_commit_files('HEAD')
        m.assert_called_once_with(
            GIT_PREFIX + ['show', '--name-only', '--pretty=format:', 'HEAD'],
            cwd=None,
        )


if __name__ == '__main__':
    unittest.main()
