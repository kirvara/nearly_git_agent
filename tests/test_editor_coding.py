# -*- coding: utf-8 -*-
"""Тесты для ui/editor/coding.py.

Проверяется decode_bytes: определение кодировки и признака
«текст / не текст». Чистая функция, Tk не нужен.

Логика decode_bytes: BOM-first, потом строгий utf-8,
потом проверка на бинарник, потом cp1251.
"""

import unittest

from ui.editor.coding import decode_bytes, BINARY_CHECK_BYTES


class TestConstants(unittest.TestCase):
    """Константы модуля."""

    def test_binary_check_bytes(self):
        """BINARY_CHECK_BYTES — положительное число."""
        self.assertIsInstance(BINARY_CHECK_BYTES, int)
        self.assertGreater(BINARY_CHECK_BYTES, 0)


class TestDecodeBytes(unittest.TestCase):
    """decode_bytes: байты → (text, encoding) или (None, None)."""

    def test_empty_bytes(self):
        """Пустые байты → пустая строка, utf-8 (BOM нет)."""
        text, enc = decode_bytes(b'')
        self.assertEqual(text, '')
        self.assertEqual(enc, 'utf-8')

    def test_ascii_utf8(self):
        """Простой ASCII → utf-8."""
        text, enc = decode_bytes(b'hello world')
        self.assertEqual(text, 'hello world')
        self.assertEqual(enc, 'utf-8')

    def test_utf8_cyrillic(self):
        """Русский текст в utf-8."""
        raw = 'Привет, мир'.encode('utf-8')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет, мир')
        self.assertEqual(enc, 'utf-8')

    def test_utf8_with_bom(self):
        """utf-8 с BOM — BOM снимается, кодировка utf-8-sig."""
        raw = b'\xef\xbb\xbfhello'
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'hello')
        self.assertEqual(enc, 'utf-8-sig')

    def test_utf16_le_with_bom(self):
        """utf-16-LE с BOM → utf-16, текст читается."""
        raw = 'Привет'.encode('utf-16')       # на Windows LE с BOM
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'utf-16')

    def test_utf32_le_with_bom(self):
        """utf-32-LE с BOM → utf-32, текст читается.

        BOM utf-32 (ff fe 00 00) начинается с BOM utf-16 (ff fe).
        Правильный порядок проверки BOM — utf-32 раньше utf-16.
        """
        raw = 'Привет'.encode('utf-32')       # на Windows LE с BOM
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'utf-32')

    def test_cp1251(self):
        """Русский текст в cp1251 — определяется после провала utf-8."""
        raw = 'Привет'.encode('cp1251')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'cp1251')

    def test_binary_garbage_returns_none(self):
        """Бинарный мусор с \\x00 → (None, None)."""
        raw = b'\x00\x01\x02\xff\xfe\xfd\x80\x81\x82'
        text, enc = decode_bytes(raw)
        self.assertIsNone(text)
        self.assertIsNone(enc)

    def test_png_header_returns_none(self):
        """Заголовок PNG содержит \\x00 → (None, None)."""
        raw = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
        text, enc = decode_bytes(raw)
        self.assertIsNone(text)
        self.assertIsNone(enc)

    def test_non_utf8_without_null_is_cp1251(self):
        """Не-utf-8 байты без \\x00 → cp1251."""
        # 0xCF 0xF0 — начало 'Пр' в cp1251; в utf-8 это невалидно
        raw = b'\xcf\xf0\xe8'
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'При')
        self.assertEqual(enc, 'cp1251')


if __name__ == '__main__':
    unittest.main()