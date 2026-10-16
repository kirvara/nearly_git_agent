# -*- coding: utf-8 -*-
"""Тесты для core.editor_io."""

import os
import sys
import tempfile
import shutil
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editor_io import write_text


class TestWriteText(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_editor_io_')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _path(self, name):
        return os.path.join(self.tmp, name)

    def _read(self, path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()

    # ---- без проверки: .txt, .md ----

    def test_write_txt(self):
        """Простой .txt — пишется без проверки."""
        path = self._path('notes.txt')
        ok, err = write_text(path, 'любой мусор def f(:\n')
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertEqual(self._read(path), 'любой мусор def f(:\n')

    def test_write_md(self):
        """.md — пишется без проверки."""
        path = self._path('README.md')
        ok, err = write_text(path, '# Заголовок\nтекст\n')
        self.assertTrue(ok)
        self.assertIsNone(err)

    def test_write_unknown_ext(self):
        """Неизвестное расширение — пишется без проверки."""
        path = self._path('data.xyz')
        ok, err = write_text(path, 'мусор (:\n')
        self.assertTrue(ok)
        self.assertIsNone(err)

    # ---- .py ----

    def test_write_py_valid(self):
        """Валидный .py — пишется."""
        path = self._path('good.py')
        ok, err = write_text(path, 'x = 1\n')
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertEqual(self._read(path), 'x = 1\n')

    def test_write_py_invalid(self):
        """Битый .py — НЕ пишется, файл не создан."""
        path = self._path('bad.py')
        ok, err = write_text(path, 'def f(:\n    pass\n')
        self.assertFalse(ok)
        self.assertIsNotNone(err)
        self.assertIn('bad.py', err)
        self.assertFalse(os.path.exists(path))

    def test_write_py_invalid_does_not_overwrite(self):
        """Битый .py не перезаписывает существующий файл."""
        path = self._path('bad.py')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('x = 1\n')

        ok, err = write_text(path, 'def f(:\n')
        self.assertFalse(ok)
        self.assertIsNotNone(err)
        # Старое содержимое на месте.
        self.assertEqual(self._read(path), 'x = 1\n')

    # ---- .json ----

    def test_write_json_valid(self):
        """Валидный .json — пишется."""
        path = self._path('ok.json')
        ok, err = write_text(path, '{"a": 1}\n')
        self.assertTrue(ok)
        self.assertIsNone(err)

    def test_write_json_invalid(self):
        """Битый .json — НЕ пишется."""
        path = self._path('bad.json')
        ok, err = write_text(path, '{"a": 1')
        self.assertFalse(ok)
        self.assertIsNotNone(err)
        self.assertIn('bad.json', err)
        self.assertFalse(os.path.exists(path))

    def test_write_json_invalid_does_not_overwrite(self):
        """Битый .json не перезаписывает существующий файл."""
        path = self._path('bad.json')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{"a": 1}\n')

        ok, err = write_text(path, '{"a": 1')
        self.assertFalse(ok)
        self.assertEqual(self._read(path), '{"a": 1}\n')

    # ---- кодировки ----

    def test_write_utf8(self):
        """UTF-8 кириллица пишется и читается."""
        path = self._path('ru.txt')
        ok, err = write_text(path, 'привет\n', encoding='utf-8')
        self.assertTrue(ok)
        self.assertEqual(self._read(path), 'привет\n')

    def test_write_cp1251(self):
        """cp1251 пишется и читается корректно."""
        path = self._path('ru.txt')
        ok, err = write_text(path, 'привет\n', encoding='cp1251')
        self.assertTrue(ok)
        with open(path, 'r', encoding='cp1251') as f:
            self.assertEqual(f.read(), 'привет\n')

    # ---- ошибки записи ----

    def test_write_to_missing_dir(self):
        """Несуществующая папка — (False, ошибка)."""
        path = os.path.join(self.tmp, 'no_such_dir', 'x.txt')
        ok, err = write_text(path, 'text')
        self.assertFalse(ok)
        self.assertIsNotNone(err)

    def test_write_newline_preserved(self):
        """\n не превращается в \r\n (newline='')."""
        path = self._path('lines.txt')
        ok, err = write_text(path, 'a\nb\nc\n')
        self.assertTrue(ok)
        with open(path, 'rb') as f:
            raw = f.read()
        self.assertEqual(raw, b'a\nb\nc\n')


if __name__ == '__main__':
    unittest.main()