# -*- coding: utf-8 -*-
"""Тесты L2: проверка целостности vault (core/verify/vault.py)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verify.base import LEVEL_ERROR, LEVEL_WARNING
from core.verify.vault import VAULT_SUBDIRS, check_vault


def _write_bytes(root, rel, text):
    """Записать файл побайтово (UTF-8)."""
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'wb') as f:
        f.write(text.encode('utf-8'))


def _make_vault(root):
    """Создать каркас vault с подпапками."""
    for sd in VAULT_SUBDIRS:
        os.makedirs(os.path.join(root, 'vault', sd), exist_ok=True)


class TestCheckVault(unittest.TestCase):
    """Проверка check_vault на временном vault."""

    def setUp(self):
        """Создать временный корень и каркас vault."""
        self.root = tempfile.mkdtemp()
        _make_vault(self.root)

    def tearDown(self):
        """Удалить временный корень."""
        shutil.rmtree(self.root, ignore_errors=True)

    def test_happy_path(self):
        """Валидный vault без ошибок."""
        _write_bytes(self.root, 'vault/plans/a.md', '---\nid: a1\ntitle: A\ncategory: plans\n---\n\n# A\n')
        r = check_vault(self.root)
        self.assertTrue(r.ok)
        self.assertEqual(r.count_by_level()[LEVEL_ERROR], 0)

    def test_missing_dir(self):
        """Нет vault/ — warning."""
        shutil.rmtree(os.path.join(self.root, 'vault'))
        r = check_vault(self.root)
        self.assertTrue(any(i.code == 'VAULT_MISSING_DIR' for i in r.issues))

    def test_unexpected_ext(self):
        """Неожиданное расширение — warning."""
        _write_bytes(self.root, 'vault/plans/x.bin', 'abc')
        r = check_vault(self.root)
        self.assertTrue(any(i.code == 'VAULT_UNEXPECTED_EXT' for i in r.issues))

    def test_unreadable_utf8(self):
        """Битый UTF-8 — error."""
        full = os.path.join(self.root, 'vault/plans/bad.md')
        with open(full, 'wb') as f:
            f.write(b'\xff\xfe\x00bad')
        r = check_vault(self.root)
        self.assertTrue(any(i.code == 'VAULT_UNREADABLE' and i.level == LEVEL_ERROR for i in r.issues))

    def test_duplicate_id(self):
        """Дубликат id — error."""
        _write_bytes(self.root, 'vault/plans/a.md', '---\nid: same\ntitle: A\ncategory: plans\n---\n')
        _write_bytes(self.root, 'vault/plans/b.md', '---\nid: same\ntitle: B\ncategory: plans\n---\n')
        r = check_vault(self.root)
        self.assertTrue(any(i.code == 'VAULT_DUPLICATE_ID' for i in r.issues))
        self.assertFalse(r.ok)

    def test_missing_meta(self):
        """id есть, title/category нет — warning."""
        _write_bytes(self.root, 'vault/plans/c.md', '---\nid: c1\n---\n')
        r = check_vault(self.root)
        self.assertTrue(any(i.code == 'VAULT_MISSING_META' for i in r.issues))
        self.assertTrue(r.ok)

    def test_path_escape(self):
        """Путь вне vault — error."""
        outside = os.path.join(self.root, 'outside.md')
        with open(outside, 'w', encoding='utf-8') as f:
            f.write('x')
        r = check_vault(self.root, scope=[outside])
        self.assertTrue(any(i.code == 'VAULT_PATH_ESCAPE' for i in r.issues))

    def test_scope_limits(self):
        """scope ограничивает набор файлов."""
        _write_bytes(self.root, 'vault/plans/ok.md', '---\nid: ok\ntitle: OK\ncategory: plans\n---\n')
        _write_bytes(self.root, 'vault/plans/bad.md', '---\nid: ok\ntitle: Bad\ncategory: plans\n---\n')
        r = check_vault(self.root, scope=['vault/plans/ok.md'])
        self.assertTrue(r.ok)


if __name__ == '__main__':
    unittest.main()