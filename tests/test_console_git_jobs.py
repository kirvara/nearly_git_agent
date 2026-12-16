"""Тесты git-команд консоли (core/console/git_jobs.py)."""

import unittest

from core.console import git_jobs

READ_ONLY_EXPECTED = [
    'blame', 'branch', 'diff', 'fetch', 'log', 'reflog', 'remote', 'show',
    'status',
]

# Изменяющие, включённые на шагах 11 (push/pull), 12.4 (stash),
# 12.5 (switch) и 12.6 (merge).
CHANGING_ENABLED = ['merge', 'pull', 'push', 'stash', 'switch']

# Изменяющие, пока выключенные (шаг 12) — все включены.
CHANGING_DISABLED = []

CHANGING_EXPECTED = sorted(CHANGING_ENABLED + CHANGING_DISABLED)

# Опасные, включённые на шагах 11 (push --force) и 12.2 (restore).
DANGEROUS_ENABLED = ['push --force', 'restore']

# Опасные, пока выключенные (бэклог).
DANGEROUS_DISABLED = ['clean -fd', 'reset --hard']

DANGEROUS_EXPECTED = sorted(DANGEROUS_ENABLED + DANGEROUS_DISABLED)


class BuildRegistryTests(unittest.TestCase):
    """Проверки реестра git-команд."""

    def test_read_only_safe_enabled(self):
        """Read-only (включая fetch): SAFE, enabled, без подтверждений."""
        reg = git_jobs.build_registry()
        for name in READ_ONLY_EXPECTED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.SAFE)
            self.assertTrue(entry.enabled)
            self.assertFalse(entry.needs_confirm)
            self.assertFalse(entry.needs_double_confirm)
            self.assertTrue(entry.hint)

    def test_changing_enabled(self):
        """push/pull/stash/switch/merge: CHANGING, enabled, needs_confirm."""
        reg = git_jobs.build_registry()
        for name in CHANGING_ENABLED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.CHANGING)
            self.assertTrue(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertFalse(entry.needs_double_confirm)
            self.assertIsNone(entry.confirm_word)

    def test_changing_disabled(self):
        """Все изменяющие включены (шаг 12.4)."""
        reg = git_jobs.build_registry()
        for name in CHANGING_DISABLED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.CHANGING)
            self.assertFalse(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertFalse(entry.needs_double_confirm)

    def test_dangerous_enabled(self):
        """push --force/restore: DANGEROUS, enabled, двойное подтверждение, слово."""
        reg = git_jobs.build_registry()
        expected_words = {'push --force': 'FORCE', 'restore': 'RESTORE'}
        for name in DANGEROUS_ENABLED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.DANGEROUS)
            self.assertTrue(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertTrue(entry.needs_double_confirm)
            self.assertEqual(entry.confirm_word, expected_words[name])

    def test_dangerous_disabled(self):
        """reset --hard / clean -fd: DANGEROUS, disabled (бэклог)."""
        reg = git_jobs.build_registry()
        for name in DANGEROUS_DISABLED:
            self.assertIn(name, reg)
            entry = reg[name]
            self.assertEqual(entry.level, git_jobs.DANGEROUS)
            self.assertFalse(entry.enabled)
            self.assertTrue(entry.needs_confirm)
            self.assertTrue(entry.needs_double_confirm)
            self.assertTrue(entry.confirm_word)

    def test_background_flags(self):
        """background=True для сетевых; read-only, restore, stash,
        switch, merge — False."""
        reg = git_jobs.build_registry()
        # Сетевые — фоновые.
        for name in ['fetch', 'push', 'pull', 'push --force']:
            self.assertTrue(reg[name].background, name)
        # Read-only (кроме fetch) — синхронные.
        for name in ['status', 'log', 'diff', 'branch', 'show', 'blame',
                     'reflog', 'remote']:
            self.assertFalse(reg[name].background, name)
        # restore, stash, switch, merge — синхронные (локальные, быстрые).
        self.assertFalse(reg['restore'].background)
        self.assertFalse(reg['stash'].background)
        self.assertFalse(reg['switch'].background)
        self.assertFalse(reg['merge'].background)
        # Disabled (бэклог) — пока не фоновые.
        for name in ['reset --hard', 'clean -fd']:
            self.assertFalse(reg[name].background, name)

    def test_checkout_not_in_registry(self):
        """checkout удалён из реестра (заменён на switch)."""
        reg = git_jobs.build_registry()
        self.assertNotIn('checkout', reg)


class IsAllowedTests(unittest.TestCase):
    """Проверки is_allowed."""

    def test_read_only_allowed(self):
        """Read-only разрешены."""
        for name in READ_ONLY_EXPECTED:
            self.assertTrue(git_jobs.is_allowed(name), name)

    def test_changing_enabled_allowed(self):
        """push/pull/stash/switch/merge разрешены."""
        for name in CHANGING_ENABLED:
            self.assertTrue(git_jobs.is_allowed(name), name)

    def test_changing_disabled_not_allowed(self):
        """Все изменяющие включены (шаг 12.4)."""
        for name in CHANGING_DISABLED:
            self.assertFalse(git_jobs.is_allowed(name), name)

    def test_dangerous_enabled_allowed(self):
        """push --force и restore разрешены (enabled=True)."""
        self.assertTrue(git_jobs.is_allowed('push --force'))
        self.assertTrue(git_jobs.is_allowed('restore'))

    def test_dangerous_disabled_not_allowed(self):
        """reset --hard / clean -fd не разрешены (бэклог)."""
        self.assertFalse(git_jobs.is_allowed('reset --hard'))
        self.assertFalse(git_jobs.is_allowed('clean -fd'))

    def test_unknown_not_allowed(self):
        """Неизвестные не разрешены."""
        self.assertFalse(git_jobs.is_allowed('rebase'))
        self.assertFalse(git_jobs.is_allowed('abrakadabra'))

    def test_checkout_not_allowed(self):
        """checkout не разрешён (заменён на switch)."""
        self.assertFalse(git_jobs.is_allowed('checkout'))
        self.assertFalse(git_jobs.is_allowed('CHECKOUT'))

    def test_case_insensitive(self):
        """Регистр не важен."""
        self.assertTrue(git_jobs.is_allowed('STATUS'))
        self.assertTrue(git_jobs.is_allowed('Log'))
        self.assertTrue(git_jobs.is_allowed('PUSH'))
        self.assertTrue(git_jobs.is_allowed('SWITCH'))
        self.assertTrue(git_jobs.is_allowed('STASH'))


class ListAllowedTests(unittest.TestCase):
    """Проверки list_allowed."""

    def test_returns_sorted_read_only(self):
        """Возвращает ровно отсортированный список read-only (включая fetch)."""
        self.assertEqual(git_jobs.list_allowed(), READ_ONLY_EXPECTED)

    def test_excludes_changing_and_dangerous(self):
        """list_allowed — только SAFE, без изменяющих и опасных."""
        allowed = git_jobs.list_allowed()
        self.assertNotIn('push', allowed)
        self.assertNotIn('pull', allowed)
        self.assertNotIn('restore', allowed)
        self.assertNotIn('push --force', allowed)
        self.assertNotIn('checkout', allowed)
        self.assertNotIn('stash', allowed)
        self.assertNotIn('switch', allowed)
        self.assertNotIn('merge', allowed)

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

class ClassifyTests(unittest.TestCase):
    """Проверки classify."""

    def test_push_plain(self):
        """`push` без force-флага -> запись push (⚠)."""
        cmd = git_jobs.classify('push', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'push')
        self.assertEqual(cmd.level, git_jobs.CHANGING)
        self.assertIsNone(cmd.confirm_word)

    def test_push_force(self):
        """`push --force` -> запись push --force (⛔, FORCE)."""
        cmd = git_jobs.classify('push', ['--force'])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'push --force')
        self.assertEqual(cmd.level, git_jobs.DANGEROUS)
        self.assertEqual(cmd.confirm_word, 'FORCE')

    def test_push_f_short(self):
        """`push -f` -> запись push --force (⛔, FORCE)."""
        cmd = git_jobs.classify('push', ['-f'])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'push --force')

    def test_push_force_with_lease(self):
        """`push --force-with-lease` -> запись push --force."""
        cmd = git_jobs.classify('push', ['--force-with-lease'])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'push --force')

    def test_push_with_args_no_force(self):
        """`push origin main` (без force) -> обычный push."""
        cmd = git_jobs.classify('push', ['origin', 'main'])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'push')

    def test_pull(self):
        """`pull` -> запись pull (⚠)."""
        cmd = git_jobs.classify('pull', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'pull')
        self.assertEqual(cmd.level, git_jobs.CHANGING)

    def test_fetch(self):
        """`fetch` -> запись fetch (SAFE)."""
        cmd = git_jobs.classify('fetch', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'fetch')
        self.assertEqual(cmd.level, git_jobs.SAFE)

    def test_restore(self):
        """`restore` -> запись restore (⛔, RESTORE)."""
        cmd = git_jobs.classify('restore', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'restore')
        self.assertEqual(cmd.level, git_jobs.DANGEROUS)
        self.assertEqual(cmd.confirm_word, 'RESTORE')

    def test_checkout_none(self):
        """`checkout` -> None: записи в реестре больше нет."""
        self.assertIsNone(git_jobs.classify('checkout', []))
        self.assertIsNone(git_jobs.classify('checkout', ['main']))

    def test_stash(self):
        """`stash` -> запись stash (⚠)."""
        cmd = git_jobs.classify('stash', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'stash')
        self.assertEqual(cmd.level, git_jobs.CHANGING)
        self.assertIsNone(cmd.confirm_word)

    def test_switch(self):
        """`switch` -> запись switch (⚠)."""
        cmd = git_jobs.classify('switch', [])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'switch')
        self.assertEqual(cmd.level, git_jobs.CHANGING)
        self.assertIsNone(cmd.confirm_word)

    def test_merge(self):
        """`merge` -> запись merge (⚠, синхронная)."""
        cmd = git_jobs.classify('merge', ['feature/x'])
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'merge')
        self.assertEqual(cmd.level, git_jobs.CHANGING)
        self.assertTrue(cmd.enabled)
        self.assertTrue(cmd.needs_confirm)
        self.assertIsNone(cmd.confirm_word)
        self.assertFalse(cmd.background)

    def test_unknown(self):
        """Неизвестная подкоманда -> None."""
        self.assertIsNone(git_jobs.classify('rebase', []))
        self.assertIsNone(git_jobs.classify('abrakadabra', []))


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

    def test_fetch_builds_argv(self):
        """`git fetch` -> [git, fetch]."""
        ok, argv = git_jobs.build_argv('fetch', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'fetch'])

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

    def test_push_builds_argv(self):
        """`git push` -> [git, push]."""
        ok, argv = git_jobs.build_argv('push', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'push'])

    def test_pull_builds_argv(self):
        """`git pull` -> [git, pull]."""
        ok, argv = git_jobs.build_argv('pull', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'pull'])

    def test_push_force_builds_argv(self):
        """`git push --force` -> [git, push, --force]."""
        ok, argv = git_jobs.build_argv('push', ['--force'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'push', '--force'])

    def test_restore_enabled(self):
        """`git restore` разрешён (шаг 12.2, ⛔ RESTORE)."""
        ok, argv = git_jobs.build_argv('restore', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'restore'])

    def test_restore_with_path(self):
        """`git restore file.txt` -> [git, restore, file.txt]."""
        ok, argv = git_jobs.build_argv('restore', ['file.txt'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'restore', 'file.txt'])

    def test_checkout_replaced(self):
        """`git checkout` -> отказ с сообщением о замене на switch."""
        ok, msg = git_jobs.build_argv('checkout', [])
        self.assertFalse(ok)
        self.assertIn('switch', msg)
        self.assertIn('checkout', msg)

    def test_checkout_with_branch_replaced(self):
        """`git checkout main` -> тот же отказ: аргументы не спасают."""
        ok, msg = git_jobs.build_argv('checkout', ['main'])
        self.assertFalse(ok)
        self.assertIn('switch', msg)

    def test_stash_enabled(self):
        """`git stash` разрешён (шаг 12.4, ⚠)."""
        ok, argv = git_jobs.build_argv('stash', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'stash'])

    def test_stash_pop(self):
        """`git stash pop` -> [git, stash, pop]."""
        ok, argv = git_jobs.build_argv('stash', ['pop'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'stash', 'pop'])

    def test_switch_enabled(self):
        """`git switch` разрешён (шаг 12.5, ⚠)."""
        ok, argv = git_jobs.build_argv('switch', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'switch'])

    def test_switch_with_branch(self):
        """`git switch main` -> [git, switch, main]."""
        ok, argv = git_jobs.build_argv('switch', ['main'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'switch', 'main'])

    def test_merge_enabled(self):
        """`git merge feature/x` разрешён (шаг 12.6, ⚠)."""
        ok, argv = git_jobs.build_argv('merge', ['feature/x'])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'merge', 'feature/x'])

    def test_merge_bare(self):
        """`git merge` без аргументов — argv собирается
        (аргументы проверяет _run_git_merge)."""
        ok, argv = git_jobs.build_argv('merge', [])
        self.assertTrue(ok)
        self.assertEqual(argv, ['git', 'merge'])

    def test_reset_hard_rejected(self):
        """`git reset --hard` пока запрещён (бэклог)."""
        ok, msg = git_jobs.build_argv('reset', ['--hard'])
        self.assertFalse(ok)
        self.assertIn('reset', msg)

    def test_unknown_rejected(self):
        """Неизвестная подкоманда запрещена."""
        ok, msg = git_jobs.build_argv('rebase', [])
        self.assertFalse(ok)
        self.assertIn('rebase', msg)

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
