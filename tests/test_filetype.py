# -*- coding: utf-8 -*-
"""Тесты для core.filetype."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.filetype import (
    JSON,
    MARKDOWN,
    OTHER,
    PYTHON,
    TEXT,
    get_file_type,
    is_checked_type,
)


class TestGetFileType(unittest.TestCase):

    # ---- python ----

    def test_py(self):
        self.assertEqual(get_file_type('core/x.py'), PYTHON)

    def test_py_uppercase(self):
        self.assertEqual(get_file_type('core/X.PY'), PYTHON)

    # ---- json ----

    def test_json(self):
        self.assertEqual(get_file_type('settings.json'), JSON)

    def test_json_uppercase(self):
        self.assertEqual(get_file_type('SETTINGS.JSON'), JSON)

    # ---- markdown ----

    def test_md(self):
        self.assertEqual(get_file_type('README.md'), MARKDOWN)

    def test_md_uppercase(self):
        self.assertEqual(get_file_type('README.MD'), MARKDOWN)

    # ---- text ----

    def test_txt(self):
        self.assertEqual(get_file_type('notes.txt'), TEXT)

    def test_txt_uppercase(self):
        self.assertEqual(get_file_type('NOTES.TXT'), TEXT)

    # ---- other ----

    def test_unknown_ext(self):
        self.assertEqual(get_file_type('image.png'), OTHER)

    def test_no_ext(self):
        self.assertEqual(get_file_type('README'), OTHER)

    def test_dotfile_no_ext(self):
        """'.gitignore' — нет расширения, OTHER."""
        self.assertEqual(get_file_type('.gitignore'), OTHER)

    def test_empty(self):
        self.assertEqual(get_file_type(''), OTHER)

    # ---- пути ----

    def test_full_path(self):
        self.assertEqual(
            get_file_type(r'D:\ai_workspace\projects\nga\core\x.py'),
            PYTHON,
        )

    def test_path_with_slash(self):
        self.assertEqual(get_file_type('core/sub/x.json'), JSON)

    def test_double_ext(self):
        """'archive.tar.py' — берём последнее расширение."""
        self.assertEqual(get_file_type('archive.tar.py'), PYTHON)


class TestIsCheckedType(unittest.TestCase):

    def test_python_checked(self):
        self.assertTrue(is_checked_type(PYTHON))

    def test_json_checked(self):
        self.assertTrue(is_checked_type(JSON))

    def test_markdown_not_checked(self):
        self.assertFalse(is_checked_type(MARKDOWN))

    def test_text_not_checked(self):
        self.assertFalse(is_checked_type(TEXT))

    def test_other_not_checked(self):
        self.assertFalse(is_checked_type(OTHER))


if __name__ == '__main__':
    unittest.main()