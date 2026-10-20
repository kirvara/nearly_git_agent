# -*- coding: utf-8 -*-
"""Тесты сбора ошибок синтаксиса для редактора (L1 версификации).

Проверяется чистая функция core.syntax_check.collect_editor_errors и
барьер ensure_clean — без tkinter, без записи на диск, без запуска кода.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from core.syntax_check import collect_editor_errors, ensure_clean, ensure_clean_files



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

class TestEnsureCleanFiles(unittest.TestCase):
    """Барьер ensure_clean_files: проверка списка файлов."""

    def test_empty_list_returns_empty(self):
        """Пустой список файлов — ошибок нет."""
        self.assertEqual(ensure_clean_files([]), [])

    def test_all_clean_returns_empty(self):
        """Все файлы валидны — ошибок нет."""
        # Создаём временные файлы для теста (изоляция через tempfile)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, 'a.py')
            f2 = os.path.join(tmp, 'b.md')
            with open(f1, 'w', encoding='utf-8') as f:
                f.write('x = 1\n')
            with open(f2, 'w', encoding='utf-8') as f:
                f.write('```python\nx = 1\n```\n')
            
            files = [(f1, 'a.py'), (f2, 'b.md')]
            self.assertEqual(ensure_clean_files(files), [])

    def test_one_broken_returns_error(self):
        """Один битый файл в списке — возвращается ошибка."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, 'a.py')
            f2 = os.path.join(tmp, 'b.py')
            with open(f1, 'w', encoding='utf-8') as f:
                f.write('x = 1\n')
            with open(f2, 'w', encoding='utf-8') as f:
                f.write('def f(:\n')
            
            files = [(f1, 'a.py'), (f2, 'b.py')]
            errors = ensure_clean_files(files)
            self.assertEqual(len(errors), 1)
            self.assertIn('b.py', errors[0])

    def test_ignores_unsupported_extensions(self):
        """Файлы .txt не проверяются и не вызывают ошибок."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, 'a.txt')
            with open(f1, 'w', encoding='utf-8') as f:
                f.write('это не питон\n')
            
            files = [(f1, 'a.txt')]
            self.assertEqual(ensure_clean_files(files), [])

    def test_missing_file_skipped(self):
        """Если файла нет на диске — он пропускается без ошибок."""
        files = [('/tmp/nonexistent_file_123.py', 'nonexistent_file_123.py')]
        self.assertEqual(ensure_clean_files(files), [])


if __name__ == '__main__':
    unittest.main()