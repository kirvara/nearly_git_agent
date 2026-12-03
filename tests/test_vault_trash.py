"""Тесты Корзины Хранилища (VaultTrash)."""

import os
import tempfile
import time
import unittest

from core.vault_trash import VaultTrash


class TestVaultTrash(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.nnga = os.path.join(self.root, '.nga')
        os.makedirs(self.nnga, exist_ok=True)
        self.trash = VaultTrash(self.nnga)

    def tearDown(self):
        self._tmp.cleanup()

    def _make(self, rel, content='x'):
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(content)
        return full

    def test_mark_and_list(self):
        self._make(os.path.join('vault', 'a.md'))
        self.assertTrue(self.trash.mark_deleted(os.path.join('vault', 'a.md')))
        items = self.trash.list_deleted()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['path'], os.path.join('vault', 'a.md'))
        self.assertEqual(items[0]['size'], 1)
        self.assertTrue(items[0]['marked_at'])

    def test_mark_missing_file(self):
        self.assertFalse(
            self.trash.mark_deleted(os.path.join('vault', 'no.md')))

    def test_double_mark_keeps_file(self):
        full = self._make(os.path.join('vault', 'a.md'))
        rel = os.path.join('vault', 'a.md')
        self.assertTrue(self.trash.mark_deleted(rel))
        self.assertTrue(self.trash.mark_deleted(rel))
        self.assertEqual(self.trash.count_deleted(), 1)
        self.assertTrue(os.path.isfile(full))

    def test_restore_keeps_file(self):
        full = self._make(os.path.join('vault', 'a.md'))
        rel = os.path.join('vault', 'a.md')
        self.trash.mark_deleted(rel)
        self.assertTrue(self.trash.restore(rel))
        self.assertEqual(self.trash.count_deleted(), 0)
        self.assertTrue(os.path.isfile(full))

    def test_changed_since_mark(self):
        rel = os.path.join('vault', 'a.md')
        self._make(rel)
        self.trash.mark_deleted(rel)
        self.assertFalse(self.trash.changed_since_mark(rel))
        time.sleep(0.05)
        self._make(rel, 'changed')
        self.assertTrue(self.trash.changed_since_mark(rel))

    def test_permanent_delete(self):
        full = self._make(os.path.join('vault', 'a.md'))
        rel = os.path.join('vault', 'a.md')
        self.trash.mark_deleted(rel)
        self.assertTrue(self.trash.permanent_delete(rel))
        self.assertFalse(os.path.isfile(full))
        self.assertEqual(self.trash.count_deleted(), 0)

    def test_delete_all_marked(self):
        self._make(os.path.join('vault', 'a.md'))
        self._make(os.path.join('vault', 'sub', 'b.md'))
        self.trash.mark_deleted(os.path.join('vault', 'a.md'))
        self.trash.mark_deleted(os.path.join('vault', 'sub', 'b.md'))
        self.assertEqual(self.trash.delete_all_marked(), 2)
        self.assertFalse(
            os.path.isfile(os.path.join(self.root, 'vault', 'a.md')))
        self.assertEqual(self.trash.list_deleted(), [])


if __name__ == '__main__':
    unittest.main()
