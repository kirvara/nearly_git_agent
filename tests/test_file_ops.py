# -*- coding: utf-8 -*-
"""
Тесты для модуля core.file_ops.
"""

import unittest
import os
import tempfile
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.file_ops import read_file, write_file, file_exists


class TestFileOps(unittest.TestCase):
    """Тесты операций с файлами."""

    def setUp(self):
        """Создать временную директорию для тестов."""
        self.temp_dir = tempfile.mkdtemp(prefix='nga_test_')
        self.test_file = os.path.join(self.temp_dir, 'test.txt')

    def tearDown(self):
        """Удалить временную директорию."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_file_exists_true(self):
        """Существующий файл возвращает True."""
        with open(self.test_file, 'w', encoding='utf-8') as f:
            f.write('test')
        self.assertTrue(file_exists(self.test_file))

    def test_file_exists_false(self):
        """Несуществующий файл возвращает False."""
        self.assertFalse(file_exists(self.test_file))

    def test_read_file_success(self):
        """Чтение существующего файла."""
        with open(self.test_file, 'w', encoding='utf-8') as f:
            f.write('привет мир')
        result = read_file(self.test_file)
        self.assertEqual(result, 'привет мир')

    def test_read_file_not_found(self):
        """Чтение несуществующего файла возвращает None."""
        self.assertIsNone(read_file(self.test_file))

    def test_read_file_directory(self):
        """Чтение директории возвращает None."""
        self.assertIsNone(read_file(self.temp_dir))

    def test_write_file_success(self):
        """Запись файла возвращает True."""
        result = write_file(self.test_file, 'новый контент')
        self.assertTrue(result)
        self.assertTrue(os.path.exists(self.test_file))

    def test_write_file_content(self):
        """Записанный контент читается обратно."""
        write_file(self.test_file, 'проверка')
        with open(self.test_file, 'r', encoding='utf-8') as f:
            self.assertEqual(f.read(), 'проверка')

    def test_write_file_creates_directory(self):
        """Запись создаёт директорию, если её нет."""
        nested = os.path.join(self.temp_dir, 'sub', 'file.txt')
        result = write_file(nested, 'test')
        self.assertTrue(result)
        self.assertTrue(os.path.exists(nested))

    def test_read_write_roundtrip(self):
        """Чтение-запись-чтение сохраняет контент."""
        original = 'строка 1\nстрока 2\nстрока 3'
        write_file(self.test_file, original)
        result = read_file(self.test_file)
        self.assertEqual(result, original)


if __name__ == '__main__':
    unittest.main()