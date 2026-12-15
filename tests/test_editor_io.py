"""Тесты для core.editor_io."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.editor_io import write_text
from core.syntax.checks import check_json, check_text
from ui.editor.coding import decode_bytes


# BOM в текстовом виде: то, что остаётся, если декодер не срезал метку.
BOM = '\ufeff'
# BOM в байтах: первые три байта файла utf-8-sig.
BOM_BYTES = b'\xef\xbb\xbf'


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

    def _read_bytes(self, path):
        with open(path, 'rb') as f:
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

    # ---- нормализация BOM (BUG-003) ----

    def test_write_sig_encoding_writes_without_bom(self):
        """utf-8-sig снимается: на диск пишется чистый utf-8 без BOM."""
        path = self._path('sig.py')
        ok, err = write_text(path, 'x = 1\n', encoding='utf-8-sig')
        self.assertTrue(ok)
        self.assertIsNone(err)
        raw = self._read_bytes(path)
        self.assertFalse(raw.startswith(BOM_BYTES))
        self.assertEqual(raw, 'x = 1\n'.encode('utf-8'))

    def test_write_underscore_sig_encoding_normalized(self):
        """Вариант utf_8_sig тоже снимается."""
        path = self._path('sig2.txt')
        ok, err = write_text(path, 'текст\n', encoding='utf_8_sig')
        self.assertTrue(ok)
        self.assertFalse(self._read_bytes(path).startswith(BOM_BYTES))

    def test_write_plain_utf8_unchanged(self):
        """Обычный utf-8 не затронут: байты на диске без BOM и без изменений."""
        path = self._path('plain.py')
        ok, err = write_text(path, 'x = 1\n', encoding='utf-8')
        self.assertTrue(ok)
        self.assertEqual(self._read_bytes(path), b'x = 1\n')

    def test_write_text_with_bom_in_memory_ok(self):
        """Текст с \ufeff в памяти (из буфера обмена) пишется без ложных ошибок."""
        path = self._path('bom_mem.py')
        ok, err = write_text(path, BOM + 'x = 1\n')
        self.assertTrue(ok)
        self.assertIsNone(err)
        # BOM из текста остаётся в содержимом, но файл валиден —
        # чистку входного текста делает check_text, не write_text.
        self.assertEqual(self._read(path), BOM + 'x = 1\n')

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
        self.assertEqual(self._read_bytes(path), b'a\nb\nc\n')


class TestDecodeBytesBom(unittest.TestCase):
    """decode_bytes: utf-8 BOM отрезается, наружу чистый utf-8 (BUG-003)."""

    def test_utf8_bom_stripped(self):
        text, enc = decode_bytes(BOM_BYTES + 'print(1)\n'.encode('utf-8'))
        self.assertEqual(enc, 'utf-8')
        self.assertFalse(text.startswith(BOM))
        self.assertEqual(text, 'print(1)\n')

    def test_no_bom_unchanged(self):
        text, enc = decode_bytes('x = 1\n'.encode('utf-8'))
        self.assertEqual(enc, 'utf-8')
        self.assertEqual(text, 'x = 1\n')

    def test_utf16_bom_still_detected(self):
        """Прочие BOM-кодировки распознаются как раньше."""
        text, enc = decode_bytes('привет\n'.encode('utf-16'))
        self.assertEqual(enc, 'utf-16')
        self.assertEqual(text, 'привет\n')


class TestChecksBom(unittest.TestCase):
    """check_text / check_json не бракуют BOM в начале текста (BUG-003)."""

    def test_check_text_bom_ok(self):
        self.assertIsNone(check_text(BOM + 'x = 1\n'))

    def test_check_text_real_error_still_caught(self):
        self.assertIsNotNone(check_text(BOM + 'def (\n'))

    def test_check_json_bom_ok(self):
        self.assertIsNone(check_json(BOM + '{"a": 1}'))

    def test_check_json_bad_still_caught(self):
        self.assertIsNotNone(check_json(BOM + '{"a": }'))


if __name__ == '__main__':
    unittest.main()