"""Тесты VaultTrash (корзина Хранилища)."""

import json
import os
import tempfile
import unittest

from core.vault import VaultTrash


class TestVaultTrash(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.trash = VaultTrash(self.tmp.name)

    def _write(self, entries):
        os.makedirs(os.path.dirname(self.trash.trash_path), exist_ok=True)
        with open(self.trash.trash_path, 'w', encoding='utf-8') as f:
            json.dump(entries, f, ensure_ascii=False)

    def test_empty_when_no_file(self):
        self.assertEqual(self.trash.list_entries(), [])

    def test_roundtrip_and_norm(self):
        self._write(['vault\\plans\\a.md', 'vault/plans/b.md'])
        self.assertEqual(self.trash.list_entries(),
                         [os.path.normpath('vault/plans/a.md'),
                          os.path.normpath('vault/plans/b.md')])

    def test_restore_removes_entry_only(self):
        self._write(['vault/plans/a.md'])
        self.assertTrue(self.trash.restore('vault\\plans\\a.md'))
        self.assertEqual(self.trash.list_entries(), [])

    def test_restore_unknown(self):
        self.assertFalse(self.trash.restore('vault/plans/nope.md'))

    def test_purge_deletes_file_and_entry(self):
        full = os.path.join(self.tmp.name, 'vault', 'plans', 'a.md')
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write('x')
        self._write(['vault\\plans\\a.md'])
        ok, err = self.trash.purge('vault/plans/a.md')
        self.assertTrue(ok, err)
        self.assertFalse(os.path.exists(full))
        self.assertEqual(self.trash.list_entries(), [])

    def test_purge_orphan(self):
        self._write(['vault/plans/ghost.md'])
        ok, err = self.trash.purge('vault/plans/ghost.md')
        self.assertTrue(ok, err)
        self.assertEqual(self.trash.list_entries(), [])

    def test_purge_all(self):
        full = os.path.join(self.tmp.name, 'vault', 'a.md')
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write('x')
        self._write(['vault\\a.md', 'vault/b.md'])
        removed, err = self.trash.purge_all()
        self.assertEqual((removed, err), (2, ''))
        self.assertFalse(os.path.exists(full))
        self.assertEqual(self.trash.list_entries(), [])

    def test_broken_json_tolerated(self):
        os.makedirs(os.path.dirname(self.trash.trash_path), exist_ok=True)
        with open(self.trash.trash_path, 'w', encoding='utf-8') as f:
            f.write('{битый')
        self.assertEqual(self.trash.list_entries(), [])

    def test_dict_format_with_metadata(self):
        self._write({
            r'vault\plans\a.md': {
                'marked_at': '2026-12-03T17:36:05',
                'size': 195,
                'mtime': 1792370000,
            },
        })
        self.assertEqual(
            self.trash.list_entries(),
            [os.path.normpath('vault/plans/a.md')],
        )


if __name__ == '__main__':
    unittest.main()