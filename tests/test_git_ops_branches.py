"""Тесты для функций работы с ветками в core.git_ops."""

import unittest
from unittest.mock import patch

from core.git_ops import (
    GIT_PREFIX,
    git_branch_create,
    git_branch_list,
    git_branch_switch,
    git_current_branch,
)


def _ok(stdout=''):
    """Успешный ответ run_command."""
    return {'success': True, 'stdout': stdout, 'stderr': '', 'returncode': 0}


def _fail(stderr=''):
    """Неуспешный ответ run_command."""
    return {'success': False, 'stdout': '', 'stderr': stderr, 'returncode': 1}


class TestGitCurrentBranch(unittest.TestCase):
    """Тесты git_current_branch."""

    def test_returns_branch_name(self):
        """Обычный случай — имя ветки без перевода строки."""
        with patch('core.git_ops._base.run_command',
                   return_value=_ok('feat/im-import\n')):
            self.assertEqual(git_current_branch(), 'feat/im-import')

    def test_strips_whitespace(self):
        """Пробелы и переводы строк по краям обрезаются."""
        with patch('core.git_ops._base.run_command', return_value=_ok('  master  \n')):
            self.assertEqual(git_current_branch(), 'master')

    def test_detached_head_returns_none(self):
        """Detached HEAD (git отдаёт 'HEAD') — None."""
        with patch('core.git_ops._base.run_command', return_value=_ok('HEAD\n')):
            self.assertIsNone(git_current_branch())

    def test_empty_stdout_returns_none(self):
        """Пустой stdout — None."""
        with patch('core.git_ops._base.run_command', return_value=_ok('')):
            self.assertIsNone(git_current_branch())

    def test_git_failure_returns_none(self):
        """Ошибка git — None."""
        with patch('core.git_ops._base.run_command',
                   return_value=_fail('not a git repository')):
            self.assertIsNone(git_current_branch())

    def test_passes_cwd_and_command(self):
        """Команда и cwd пробрасываются в run_command без искажений."""
        with patch('core.git_ops._base.run_command', return_value=_ok('master\n')) as m:
            git_current_branch(cwd='D:/tmp/repo')
            args, kwargs = m.call_args
            self.assertEqual(
                args[0],
                [*GIT_PREFIX, 'rev-parse', '--abbrev-ref', 'HEAD'],
            )
            self.assertEqual(kwargs.get('cwd'), 'D:/tmp/repo')


class TestGitBranchList(unittest.TestCase):
    """Тесты git_branch_list."""

    def test_parses_two_branches(self):
        """Две ветки, одна текущая."""
        out = 'feat/im-import|*\nmaster| \n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            branches = git_branch_list()
        self.assertEqual(branches, [
            {'name': 'feat/im-import', 'is_current': True},
            {'name': 'master', 'is_current': False},
        ])

    def test_empty_output_returns_empty_list(self):
        """Пустой вывод (нет веток / пустой репо) — []."""
        with patch('core.git_ops._base.run_command', return_value=_ok('')):
            self.assertEqual(git_branch_list(), [])

    def test_blank_lines_skipped(self):
        """Пустые строки в выводе пропускаются."""
        out = '\n\nmaster|*\n\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            self.assertEqual(
                git_branch_list(),
                [{'name': 'master', 'is_current': True}],
            )

    def test_git_failure_returns_empty_list(self):
        """Ошибка git — []."""
        with patch('core.git_ops._base.run_command',
                   return_value=_fail('not a git repository')):
            self.assertEqual(git_branch_list(), [])

    def test_branch_name_with_slash(self):
        """Имя ветки со слешем парсится корректно (разделитель — только '|')."""
        out = 'feat/im-import|*\n'
        with patch('core.git_ops._base.run_command', return_value=_ok(out)):
            self.assertEqual(
                git_branch_list(),
                [{'name': 'feat/im-import', 'is_current': True}],
            )

    def test_passes_cwd_and_command(self):
        """Команда и cwd пробрасываются в run_command."""
        with patch('core.git_ops._base.run_command',
                   return_value=_ok('master|*\n')) as m:
            git_branch_list(cwd='D:/tmp/repo')
            args, kwargs = m.call_args
            self.assertEqual(
                args[0],
                [*GIT_PREFIX, 'branch', '--format=%(refname:short)|%(HEAD)'],
            )
            self.assertEqual(kwargs.get('cwd'), 'D:/tmp/repo')


class TestGitBranchCreate(unittest.TestCase):
    """Тесты git_branch_create."""

    def test_success_returns_run_command_result(self):
        """Успешное создание — возвращается dict run_command как есть."""
        with patch('core.git_ops._base.run_command', return_value=_ok()) as m:
            result = git_branch_create('feat/new')
        self.assertTrue(result['success'])
        self.assertEqual(
            m.call_args[0][0],
            [*GIT_PREFIX, 'switch', '-c', 'feat/new'],
        )

    def test_failure_propagated(self):
        """Ошибка git пробрасывается без искажений."""
        with patch('core.git_ops._base.run_command',
                   return_value=_fail('already exists')):
            result = git_branch_create('master')
        self.assertFalse(result['success'])
        self.assertIn('already exists', result['stderr'])

    def test_passes_cwd(self):
        """cwd пробрасывается в run_command."""
        with patch('core.git_ops._base.run_command', return_value=_ok()) as m:
            git_branch_create('feat/x', cwd='D:/tmp/repo')
            self.assertEqual(m.call_args[1].get('cwd'), 'D:/tmp/repo')


class TestGitBranchSwitch(unittest.TestCase):
    """Тесты git_branch_switch."""

    def test_success_returns_run_command_result(self):
        """Успешное переключение — dict run_command как есть."""
        with patch('core.git_ops._base.run_command',
                   return_value=_ok("Switched to branch 'master'\n")) as m:
            result = git_branch_switch('master')
        self.assertTrue(result['success'])
        self.assertEqual(m.call_args[0][0], [*GIT_PREFIX, 'switch', 'master'])

    def test_failure_propagated(self):
        """Ошибка git (нет ветки) пробрасывается без искажений."""
        with patch('core.git_ops._base.run_command',
                   return_value=_fail("pathspec 'nope' did not match")):
            result = git_branch_switch('nope')
        self.assertFalse(result['success'])
        self.assertIn('did not match', result['stderr'])

    def test_passes_cwd(self):
        """cwd пробрасывается в run_command."""
        with patch('core.git_ops._base.run_command', return_value=_ok()) as m:
            git_branch_switch('feat/x', cwd='D:/tmp/repo')
            self.assertEqual(m.call_args[1].get('cwd'), 'D:/tmp/repo')


if __name__ == '__main__':
    unittest.main()
