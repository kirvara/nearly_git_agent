"""Тесты фильтрации служебных файлов NGA (core.git_state)."""
import os
import shutil
import subprocess
import tempfile
import unittest

from core.git_state import filter_noise, has_changes, is_noise_path


class TestIsNoisePath(unittest.TestCase):
    def test_session_files(self):
        for name in ('nga.lock', 'settings.json', '.nga_versions.json'):
            self.assertTrue(is_noise_path(name))

    def test_noise_dir_prefix(self):
        self.assertTrue(is_noise_path('vault/secret.bin'))
        self.assertTrue(is_noise_path('vault\\secret.bin'))

    def test_normal_files(self):
        for name in ('main.py', 'tests/test_a.py', 'README.md'):
            self.assertFalse(is_noise_path(name))

    def test_normalization(self):
        self.assertTrue(is_noise_path('"nga.lock"'))
        self.assertTrue(is_noise_path(' nga.lock '))

    def test_nested_session_name_not_noise(self):
        # NGA создаёт nga.lock только в корне проекта:
        # вложенный путь — это файл пользователя, не служебный.
        self.assertFalse(is_noise_path('sub\\nga.lock'))
        self.assertFalse(is_noise_path('sub/nga.lock'))


class TestFilterNoise(unittest.TestCase):
    def test_drops_session_lines(self):
        text = '?? nga.lock\n?? settings.json\n M core/git_state.py\n'
        self.assertEqual(filter_noise(text), ' M core/git_state.py')

    def test_empty_stays_empty(self):
        self.assertEqual(filter_noise(''), '')

    def test_only_noise_becomes_empty(self):
        self.assertEqual(filter_noise('?? nga.lock\n?? settings.json\n'), '')


class TestHasChanges(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_git_state_')
        subprocess.run(
            ['git', 'init'], cwd=self.tmp,
            capture_output=True, check=True,
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _commit_all(self):
        with open(os.path.join(self.tmp, 'README.md'), 'w') as f:
            f.write('init')
        for cmd in (
            ['git', 'config', 'user.email', 't@t'],
            ['git', 'config', 'user.name', 't'],
            ['git', 'add', '-A'],
            ['git', 'commit', '-m', 'init', '-q'],
        ):
            subprocess.run(cmd, cwd=self.tmp, capture_output=True, check=True)

    def test_clean_repo(self):
        self._commit_all()
        self.assertFalse(has_changes(cwd=self.tmp))

    def test_only_session_files_is_clean(self):
        self._commit_all()
        with open(os.path.join(self.tmp, 'nga.lock'), 'w') as f:
            f.write('1')
        with open(os.path.join(self.tmp, 'settings.json'), 'w') as f:
            f.write('{}')
        self.assertFalse(has_changes(cwd=self.tmp))

    def test_real_change_is_dirty(self):
        self._commit_all()
        with open(os.path.join(self.tmp, 'real.py'), 'w') as f:
            f.write('x = 1')
        self.assertTrue(has_changes(cwd=self.tmp))

    def test_real_change_with_session_noise(self):
        self._commit_all()
        with open(os.path.join(self.tmp, 'nga.lock'), 'w') as f:
            f.write('1')
        with open(os.path.join(self.tmp, 'real.py'), 'w') as f:
            f.write('x = 1')
        self.assertTrue(has_changes(cwd=self.tmp))
