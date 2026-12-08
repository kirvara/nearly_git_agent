"""Барьер switch/checkout: dirty_status возвращает грязь и отсеивает шум.

Сценарий полигона, на котором барьер молчал: правка в readme.md
должна блокировать переключение, а nga.lock/settings.json/vault — нет.
"""
import os
import shutil
import tempfile
import unittest

from core.git_state import dirty_status
from core.shell_ops import run_command


class DirtyStatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        run_command(['git', 'init'], cwd=self.tmp)
        run_command(['git', 'config', 'user.email', 'test@example.com'], cwd=self.tmp)
        run_command(['git', 'config', 'user.name', 'Test'], cwd=self.tmp)
        with open(os.path.join(self.tmp, 'readme.md'), 'w', encoding='utf-8') as f:
            f.write('v1\n')
        run_command(['git', 'add', 'readme.md'], cwd=self.tmp)
        run_command(['git', 'commit', '-m', 'init'], cwd=self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _noise_files(self):
        for name in ('nga.lock', 'settings.json', '.nga_versions.json'):
            with open(os.path.join(self.tmp, name), 'w', encoding='utf-8') as f:
                f.write('{}\n')
        os.makedirs(os.path.join(self.tmp, 'vault'), exist_ok=True)
        with open(os.path.join(self.tmp, 'vault', 'x.txt'), 'w', encoding='utf-8') as f:
            f.write('x\n')

    def test_clean_tree(self):
        self.assertEqual(dirty_status(cwd=self.tmp), '')

    def test_noise_only_is_clean(self):
        self._noise_files()
        self.assertEqual(dirty_status(cwd=self.tmp), '')

    def test_user_change_is_reported(self):
        self._noise_files()
        with open(os.path.join(self.tmp, 'readme.md'), 'w', encoding='utf-8') as f:
            f.write('v2\n')
        dirty = dirty_status(cwd=self.tmp)
        self.assertIn('readme.md', dirty)
        self.assertNotIn('nga.lock', dirty)
        self.assertNotIn('settings.json', dirty)
        self.assertNotIn('vault/', dirty)

    def test_not_a_repo_is_none(self):
        other = tempfile.mkdtemp()
        try:
            self.assertIsNone(dirty_status(cwd=other))
        finally:
            shutil.rmtree(other, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
