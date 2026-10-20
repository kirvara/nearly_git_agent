# -*- coding: utf-8 -*-
"""Тесты сбора ошибок синтаксиса для редактора (L1 версификации).

Проверяется чистая функция core.syntax_check.collect_editor_errors и
барьер ensure_clean — без tkinter, без записи на диск, без запуска кода.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.syntax_check import collect_editor_errors, ensure_clean


class TestCollectEditorErrors(unittest.TestCase):
    """Проверка collect_editor_errors на .py и .md."""

    def test_valid_python_no_errors(self):
        """Корректный .py — ошибок нет."""
        errors = collect_editor_errors('x = 1\n', '/tmp/a.py', 'a.py')
        self.assertEqual(errors, [])

    def test_broken_python_has_error(self):
        """Битый .py — одна ошибка с именем файла."""
        errors = collect_editor_errors('def f(:\n    pass\n', '/tmp/a.py', 'a.py')
        self.assertEqual(len(errors), 1)
        self.assertIn('a.py', errors[0])

    def test_md_with_valid_python_block(self):
        """Markdown с корректным блоком python — ошибок нет."""
        text = 'текст\n```python\nx = 1\n```\n'
        errors = collect_editor_errors(text, '/tmp/a.md', 'a.md')
        self.assertEqual(errors, [])

    def test_md_with_broken_python_block(self):
        """Markdown с битым блоком python — ошибка с меткой блока."""
        text = 'текст\n```python\ndef f(:\n```\n'
        errors = collect_editor_errors(text, '/tmp/a.md', 'a.md')
        self.assertEqual(len(errors), 1)
        self.assertIn('блок 1', errors[0])

    def test_md_without_python_blocks(self):
        """Markdown без блоков python — ошибок нет."""
        errors = collect_editor_errors('просто текст\n', '/tmp/a.md', 'a.md')
        self.assertEqual(errors, [])

    def test_unknown_extension_returns_empty(self):
        """Неизвестное расширение — проверка неприменима, пустой список."""
        errors = collect_editor_errors('...', '/tmp/a.txt', 'a.txt')
        self.assertEqual(errors, [])


class TestEnsureClean(unittest.TestCase):
    """Барьер ensure_clean: None при чистом синтаксисе, строка при ошибке."""

    def test_clean_python_returns_none(self):
        """Корректный .py — барьер пропускает (None)."""
        self.assertIsNone(ensure_clean('x = 1\n', '/tmp/a.py', 'a.py'))

    def test_broken_python_returns_message(self):
        """Битый .py — барьер возвращает сообщение с номерами строк."""
        msg = ensure_clean('def f(:\n    pass\n', '/tmp/a.py', 'a.py')
        self.assertIsNotNone(msg)
        self.assertIn('Операция отменена', msg)
        self.assertIn('a.py', msg)

    def test_clean_markdown_returns_none(self):
        """Markdown с корректным блоком — барьер пропускает."""
        text = '```python\nx = 1\n```\n'
        self.assertIsNone(ensure_clean(text, '/tmp/a.md', 'a.md'))

    def test_broken_markdown_returns_message(self):
        """Markdown с битым блоком — барьер возвращает сообщение."""
        text = '```python\ndef f(:\n```\n'
        msg = ensure_clean(text, '/tmp/a.md', 'a.md')
        self.assertIsNotNone(msg)
        self.assertIn('блок 1', msg)


if __name__ == '__main__':
    unittest.main()