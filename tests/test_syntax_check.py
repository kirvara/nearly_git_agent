# -*- coding: utf-8 -*-
"""Тесты для core.syntax_check."""

import os
import sys
import tempfile
import shutil
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.syntax_check import check_syntax, SyntaxIssue


class TestCheckSyntax(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_syntax_')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, rel_path, text):
        """Создать файл с нужным содержимым. Возвращает полный путь."""
        full = os.path.join(self.tmp, rel_path.replace('/', os.sep))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(text)
        return full

    # ---- пустые и чистые случаи ----

    def test_empty_project(self):
        """Нет .py — пустой список."""
        self.assertEqual(check_syntax(self.tmp), [])

    def test_all_valid(self):
        """Несколько валидных файлов — пустой список."""
        self._write('a.py', 'x = 1\n')
        self._write('sub/b.py', 'def f():\n    return 2\n')
        self.assertEqual(check_syntax(self.tmp), [])

    # ---- ошибки ----

    def test_syntax_error(self):
        """Один битый файл — одна запись с правильным rel_path."""
        self._write('bad.py', 'def f(:\n    pass\n')
        issues = check_syntax(self.tmp)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].rel_path, 'bad.py')
        self.assertIsInstance(issues[0], SyntaxIssue)
        self.assertTrue(issues[0].message)

    def test_indentation_error(self):
        """IndentationError тоже ловится."""
        self._write('bad.py', 'def f():\nreturn 1\n')
        issues = check_syntax(self.tmp)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].rel_path, 'bad.py')

    def test_multiple_errors_sorted(self):
        """Ошибки в разных файлах — отсортированы по rel_path."""
        self._write('z.py', 'def f(:\n')
        self._write('a.py', 'def g(:\n')
        self._write('m/b.py', 'def h(:\n')
        issues = check_syntax(self.tmp)
        paths = [i.rel_path for i in issues]
        self.assertEqual(paths, ['a.py', 'm/b.py', 'z.py'])

    # ---- игноры ----

    def test_ignored_dir_skipped(self):
        """Битый .py в __pycache__ не проверяется."""
        self._write('__pycache__/bad.py', 'def f(:\n')
        self.assertEqual(check_syntax(self.tmp), [])

    def test_non_py_skipped(self):
        """Не-.py файл не проверяется, даже если внутри мусор."""
        self._write('notes.txt', 'def f(:\n')
        self.assertEqual(check_syntax(self.tmp), [])

    # ---- rel_path ----

    def test_rel_path_uses_slash(self):
        """Путь в подпапке — через '/', а не os.sep."""
        self._write('sub/bad.py', 'def f(:\n')
        issues = check_syntax(self.tmp)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].rel_path, 'sub/bad.py')


if __name__ == '__main__':
    unittest.main()