# -*- coding: utf-8 -*-
"""Тесты L3: проверка импортов (core/verify/imports.py)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verify.base import LEVEL_ERROR
from core.verify.imports import check_imports


def _write(root, rel, text):
    """Записать файл по относительному пути."""
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(text)


class TestCheckImports(unittest.TestCase):
    """Проверка check_imports на временном проекте."""

    def setUp(self):
        """Создать временный корень проекта."""
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        """Удалить временный корень."""
        shutil.rmtree(self.root, ignore_errors=True)

    def test_valid_import(self):
        """Существующий модуль — без ошибок."""
        _write(self.root, 'core/__init__.py', '')
        _write(self.root, 'core/a.py', '')
        _write(self.root, 'core/b.py', 'from core.a import x\n')
        r = check_imports(self.root)
        self.assertTrue(r.ok)

    def test_missing_module(self):
        """Несуществующий модуль — IMPORT_MISSING."""
        _write(self.root, 'core/__init__.py', '')
        _write(self.root, 'core/b.py', 'from core.nope import x\n')
        r = check_imports(self.root)
        self.assertFalse(r.ok)
        self.assertTrue(any(i.code == 'IMPORT_MISSING' for i in r.issues))

    def test_relative_import_ok(self):
        """Относительный импорт внутри пакета — без ошибок."""
        _write(self.root, 'core/pkg/__init__.py', '')
        _write(self.root, 'core/pkg/checks.py', 'X = 1\n')
        _write(self.root, 'core/pkg/project.py', 'from .checks import X\n')
        r = check_imports(self.root)
        self.assertTrue(r.ok)

    def test_syntax_error(self):
        """Битый синтаксис — IMPORT_SYNTAX_ERROR."""
        _write(self.root, 'core/__init__.py', '')
        _write(self.root, 'core/bad.py', 'def f(:\n')
        r = check_imports(self.root)
        self.assertFalse(r.ok)
        self.assertTrue(any(i.code == 'IMPORT_SYNTAX_ERROR' for i in r.issues))

    def test_scope_limits_files(self):
        """scope ограничивает набор файлов (режим dynamic)."""
        _write(self.root, 'core/__init__.py', '')
        _write(self.root, 'core/good.py', 'import os\n')
        _write(self.root, 'core/bad.py', 'from core.nope import x\n')
        r = check_imports(self.root, scope=['core/good.py'])
        self.assertTrue(r.ok)

    def test_stdlib_skipped(self):
        """stdlib-импорты не считаются ошибкой."""
        _write(self.root, 'core/__init__.py', '')
        _write(self.root, 'core/b.py', 'import sys\nimport os\nfrom typing import List\n')
        r = check_imports(self.root)
        self.assertTrue(r.ok)


if __name__ == '__main__':
    unittest.main()