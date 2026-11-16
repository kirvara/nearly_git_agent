# -*- coding: utf-8 -*-
"""Тесты для core.syntax_check."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.syntax_check import (
    SyntaxIssue,
    check_json,
    check_syntax,
    check_text,
)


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

class TestCheckText(unittest.TestCase):
    """Тесты check_text — проверка синтаксиса Python-текста."""

    def test_valid(self):
        """Простой валидный код — None."""
        self.assertIsNone(check_text('x = 1\n', 'x.py'))

    def test_valid_function(self):
        """Функция — None."""
        self.assertIsNone(check_text('def f():\n    return 1\n', 'x.py'))

    def test_empty(self):
        """Пустая строка — валидный Python."""
        self.assertIsNone(check_text('', 'x.py'))

    def test_syntax_error(self):
        """Битый синтаксис — строка с ошибкой."""
        result = check_text('def f(:\n    pass\n', 'bad.py')
        self.assertIsNotNone(result)
        self.assertIn('bad.py', result)

    def test_indentation_error(self):
        """IndentationError тоже ловится."""
        result = check_text('def f():\nreturn 1\n', 'bad.py')
        self.assertIsNotNone(result)
        self.assertIn('bad.py', result)

    def test_line_number_in_message(self):
        """В сообщении есть номер строки ошибки."""
        result = check_text('x = 1\ny = (\n', 'bad.py')
        self.assertIsNotNone(result)
        self.assertIn('bad.py', result)
        # compile() указывает строку, где началась незакрытая
        # скобка (строка 2), а не конец файла.
        self.assertIn(':2:', result)

    def test_filename_default(self):
        """Без filename — '<editor>' в сообщении."""
        result = check_text('def f(:\n')
        self.assertIsNotNone(result)
        self.assertIn('<editor>', result)

    def test_null_byte_value_error(self):
        """Нулевой байт — ValueError, не падаем."""
        result = check_text('x = 1\x00\n', 'bad.py')
        self.assertIsNotNone(result)

    def test_unicode_valid(self):
        """Кириллица в коде — валидно."""
        self.assertIsNone(check_text('# комментарий\nx = "привет"\n', 'x.py'))


class TestCheckJson(unittest.TestCase):
    """Тесты check_json — проверка структуры JSON-текста."""

    def test_valid_object(self):
        """Простой объект — None."""
        self.assertIsNone(check_json('{"a": 1}', 'x.json'))

    def test_valid_array(self):
        """Массив — None."""
        self.assertIsNone(check_json('[1, 2, 3]', 'x.json'))

    def test_valid_nested(self):
        """Вложенная структура — None."""
        self.assertIsNone(check_json(
            '{"a": {"b": [1, 2, {"c": null}]}}', 'x.json'
        ))

    def test_valid_empty_object(self):
        self.assertIsNone(check_json('{}', 'x.json'))

    def test_invalid_syntax(self):
        """Пропущена запятая — ошибка."""
        result = check_json('{"a": 1 "b": 2}', 'bad.json')
        self.assertIsNotNone(result)
        self.assertIn('bad.json', result)

    def test_invalid_unclosed(self):
        """Не закрыта скобка — ошибка."""
        result = check_json('{"a": 1', 'bad.json')
        self.assertIsNotNone(result)
        self.assertIn('bad.json', result)

    def test_empty(self):
        """Пустая строка — не валидный JSON."""
        result = check_json('', 'bad.json')
        self.assertIsNotNone(result)

    def test_trailing_comma(self):
        """Висячая запятая — не валидный JSON."""
        result = check_json('{"a": 1,}', 'bad.json')
        self.assertIsNotNone(result)

    def test_plain_text(self):
        """Обычный текст — не валидный JSON."""
        result = check_json('hello world', 'bad.json')
        self.assertIsNotNone(result)


if __name__ == '__main__':
    unittest.main()