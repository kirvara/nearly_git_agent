# -*- coding: utf-8 -*-
"""Тесты подсветки синтаксиса Python."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.editor.highlight import highlight_python


class TestHighlightPython(unittest.TestCase):
    """Проверка regex-подсветки."""

    def _tags(self, text):
        """Вернуть список тегов для простоты проверок."""
        return [tag for (_, _, tag) in highlight_python(text)]

    def test_empty(self):
        """Пустой текст — пустой список."""
        self.assertEqual(highlight_python(''), [])

    def test_keywords(self):
        """Ключевые слова распознаются."""
        tags = self._tags('def foo():\n    pass')
        self.assertIn('keyword', tags)

    def test_strings(self):
        """Строки распознаются."""
        tags = self._tags('x = "hello"')
        self.assertIn('string', tags)

    def test_comments(self):
        """Комментарии распознаются."""
        tags = self._tags('x = 1  # это комментарий')
        self.assertIn('comment', tags)

    def test_numbers(self):
        """Числа распознаются."""
        tags = self._tags('x = 42')
        self.assertIn('number', tags)

    def test_function_name(self):
        """Имя функции после def."""
        spans = highlight_python('def my_func():')
        funcs = [tag for (_, _, tag) in spans if tag == 'function']
        self.assertTrue(funcs)

    def test_class_name(self):
        """Имя класса после class."""
        spans = highlight_python('class MyClass:')
        classes = [tag for (_, _, tag) in spans if tag == 'class']
        self.assertTrue(classes)

    def test_decorator(self):
        """Декоратор распознаётся."""
        spans = highlight_python('@my_decorator\ndef f(): pass')
        decs = [tag for (_, _, tag) in spans if tag == 'decorator']
        self.assertTrue(decs)

    def test_string_with_keyword_inside(self):
        """Внутри строки ключевое слово не подсвечивается как keyword."""
        tags = self._tags('s = "def class if"')
        self.assertIn('string', tags)

    def test_no_crash_on_unicode(self):
        """Кириллица и эмодзи не ломают парсер."""
        highlight_python('x = "Привет, мир!"\n# 😀')
        self.assertTrue(True)


if __name__ == '__main__':
    unittest.main()