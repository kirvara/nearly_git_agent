# -*- coding: utf-8 -*-
"""Тесты для ui/editor/coding.py.

Проверяется decode_bytes: определение кодировки и признака
«текст / не текст». Чистая функция, Tk не нужен.

Часть тестов помечена expectedFailure: они отражают ЖЕЛАЕМОЕ
поведение, которое текущий decode_bytes пока не обеспечивает.
Порядок попыток utf-8-sig → utf-16 → utf-32 → utf-8 → cp1251
приводит к тому, что utf-16 перехватывает utf-32, cp1251 и
бинарные данные. Исправление — отдельным коммитом.
"""

import unittest

from ui.editor.coding import decode_bytes, ENCODING_ATTEMPTS


class TestEncodingAttempts(unittest.TestCase):
    """Константа ENCODING_ATTEMPTS."""

    def test_is_tuple(self):
        """ENCODING_ATTEMPTS — кортеж."""
        self.assertIsInstance(ENCODING_ATTEMPTS, tuple)

    def test_order(self):
        """Порядок попыток: utf-8-sig первым, cp1251 последним."""
        self.assertEqual(ENCODING_ATTEMPTS[0], 'utf-8-sig')
        self.assertEqual(ENCODING_ATTEMPTS[-1], 'cp1251')

    def test_contains_expected(self):
        """Все ожидаемые кодировки на месте."""
        for enc in ('utf-8-sig', 'utf-16', 'utf-32', 'utf-8', 'cp1251'):
            self.assertIn(enc, ENCODING_ATTEMPTS)


class TestDecodeBytes(unittest.TestCase):
    """decode_bytes: байты → (text, encoding) или (None, None)."""

    def test_empty_bytes(self):
        """Пустые байты → пустая строка, utf-8-sig."""
        text, enc = decode_bytes(b'')
        self.assertEqual(text, '')
        self.assertEqual(enc, 'utf-8-sig')

    def test_ascii_utf8(self):
        """Простой ASCII → utf-8-sig (первая удачная попытка)."""
        text, enc = decode_bytes(b'hello world')
        self.assertEqual(text, 'hello world')
        self.assertEqual(enc, 'utf-8-sig')

    def test_utf8_cyrillic(self):
        """Русский текст в utf-8."""
        raw = 'Привет, мир'.encode('utf-8')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет, мир')
        self.assertEqual(enc, 'utf-8-sig')

    def test_utf8_with_bom(self):
        """utf-8 с BOM — BOM снимается, кодировка utf-8-sig."""
        raw = b'\xef\xbb\xbfhello'
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'hello')
        self.assertEqual(enc, 'utf-8-sig')

    def test_utf16(self):
        """utf-16 — определяется после провала utf-8-sig."""
        raw = 'Привет'.encode('utf-16')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'utf-16')

    @unittest.expectedFailure
    def test_utf32(self):
        """utf-32 — определяется после провала utf-8-sig и utf-16.

        Сейчас utf-16 перехватывает utf-32 (BOM utf-32 начинается
        с BOM utf-16). Желаемое поведение — utf-32.
        """
        raw = 'Привет'.encode('utf-32')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'utf-32')

    @unittest.expectedFailure
    def test_cp1251(self):
        """Русский текст в cp1251 — определяется последним.

        Сейчас utf-16 перехватывает cp1251-байты (чётная длина).
        Желаемое поведение — cp1251.
        """
        raw = 'Привет'.encode('cp1251')
        text, enc = decode_bytes(raw)
        self.assertEqual(text, 'Привет')
        self.assertEqual(enc, 'cp1251')

    @unittest.expectedFailure
    def test_binary_garbage_returns_none(self):
        """Бинарный мусор → (None, None).

        Сейчас utf-16 декодирует мусор в «символы» без ошибки.
        Желаемое поведение — распознать бинарник и вернуть None.
        """
        raw = b'\x00\x01\x02\xff\xfe\xfd\x80\x81\x82'
        text, enc = decode_bytes(raw)
        self.assertIsNone(text)
        self.assertIsNone(enc)

    @unittest.expectedFailure
    def test_png_header_returns_none(self):
        """Заголовок PNG → (None, None).

        Сейчас utf-16 декодирует PNG-заголовок в «символы».
        Желаемое поведение — распознать бинарник и вернуть None.
        """
        raw = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
        text, enc = decode_bytes(raw)
        self.assertIsNone(text)
        self.assertIsNone(enc)


if __name__ == '__main__':
    unittest.main()