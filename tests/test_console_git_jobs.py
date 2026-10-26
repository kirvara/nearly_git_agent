"""Тесты git-команд консоли (core/console/git_jobs.py)."""

import unittest

from core.console import git_jobs


READ_ONLY_EXPECTED = [
    'blame', 'branch', 'diff', 'log', 'reflog', 'remote', 'show', 'status',
]

CHANGING_EXPECTED = [
    'checkout', 'fetch', 'pull', 'push', 'restore', 'stash',
]

DANGEROUS_EXPECTED = [
    'clean -fd', 'push --force', 'reset --hard',
]


class BuildRegistryTests(unittest.TestCase):
    """Проверки реестра git-команд."""

    def test_read_only_safe_enabled(self):
        """Read-only команды: SAFE, enabled, без подтверждений."""
        reg = git_jobs.build_registry()
        for name in READ_ONLY_EXPECTED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.SAFE)
            self.assertTrue(entry.enabled)
            self.assertFalse(entry.needs_confirm)
            self.assertFalse(entry.needs_double_confirm)
            self.assertTrue(entry.hint)

    def test_changing_disabled(self):
        """Изменяющие: CHANGING, disabled, needs_confirm."""
        reg = git_jobs.build_registry()
        for name in CHANGING_EXPECTED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.CHANGING)
            self.assertFalse(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertFalse(entry.needs_double_confirm)

    def test_dangerous_double_confirm(self):
        """Опасные: DANGEROUS, disabled, двойное подтверждение."""
        reg = git_jobs.build_registry()
        for name in DANGEROUS_EXPECTED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.DANGEROUS)
            self.assertFalse(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertTrue(entry.needs_double_confirm)


class IsAllowedTests(unittest.TestCase):
    """Проверки is_allowed."""

    def test_read_only_allowed(self):
        """Read-only разрешены."""
        for name in READ_ONLY_EXPECTED:
            self.assertTrue(git_jobs.is_allowed(name), name)

    def test_changing_not_allowed(self):
        """Изменяющие не разрешены (пока)."""
        for name in CHANGING_EXPECTED:
            self.assertFalse(git_jobs.is_allowed(name), name)

    def test_unknown_not_allowed(self):
        """Неизвестные не разрешены."""
        self.assertFalse(git_jobs.is_allowed('merge'))
        self.assertFalse(git_jobs.is_allowed('rebase'))

    def test_case_insensitive(self):
        """Регистр не важен."""
        self.assertTrue(git_jobs.is_allowed('STATUS'))
        self.assertTrue(git_jobs.is_allowed('Log'))


class ListAllowedTests(unittest.TestCase):
    """Проверки list_allowed."""

    def test_returns_sorted_read_only(self):
        """Возвращает ровно отсортированный список read-only."""
        self.assertEqual(git_jobs.list_allowed(), READ_ONLY_EXPECTED)


class ValidateRemoteArgsTests(unittest.TestCase):
    """Проверки validate_remote_args."""

    def test_dash_v_ok(self):
        """-v разрешён."""
        ok, msg = git_jobs.validate_remote_args(['-v'])
        self.assertTrue(ok)
        self.assertEqual(msg, '')

    def test_long_verbose_ok(self):
        """--verbose разрешён."""
        ok, msg = git_jobs.validate_remote_args(['--verbose'])
        self.assertTrue(ok)
        self.assertEqual(msg, '')

    def test_empty_rejected(self):
        """Пустые аргументы запрещены."""
        ok, msg = git_jobs.validate_remote_args([])
        self.assertFalse(ok)
        self.assertIn('git remote -v', msg)

    def test_origin_rejected(self):
        """`origin` запрещён."""
        ok, msg = git_jobs.validate_remote_args(['origin'])
        self.assertFalse(ok)
        self.assertIn('git remote -v', msg)


class BuildArgvTests(unittest.TestCase):
    """Проверки build_argv."""

    def test_simple_read_only(self):
        """`git status` -> [git, status]."""
        ok, argv = git_jobs.build_argv('status', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'status'])

    def test_read_only_with_args(self):
        """`git log -3` -> [git, log, -3]."""
        ok, argv = git_jobs.build_argv('log', ['-3'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'log', '-3'])

    def test_remote_dash_v(self):
        """`git remote -v` разрешён."""
        ok, argv = git_jobs.build_argv('remote', ['-v'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'remote', '-v'])

    def test_remote_origin_rejected(self):
        """`git remote origin` запрещён."""
        ok, msg = git_jobs.build_argv('remote', ['origin'])
        self.assertFalse(ok)
        self.assertIn('git remote -v', msg)

    def test_push_rejected_with_message(self):
        """`git push` запрещён, сообщение содержит подкоманду и список."""
        ok, msg = git_jobs.build_argv('push', [])
        self.assertFalse(ok)
        self.assertIn('push', msg)
        self.assertIn('status', msg)
        self.assertIn('log', msg)

    def test_unknown_rejected(self):
        """Неизвестная подкоманда запрещена."""
        ok, msg = git_jobs.build_argv('merge', [])
        self.assertFalse(ok)
        self.assertIn('merge', msg)

    def test_case_insensitive(self):
        """Регистр подкоманды не важен."""
        ok, argv = git_jobs.build_argv('STATUS', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'status'])

        ok, argv = git_jobs.build_argv('Log', ['-1'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'log', '-1'])


if __name__ == '__main__':
    unittest.main()