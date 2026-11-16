 # -*- coding: utf-8 -*-
import unittest

from core.editor_search import find_all, get_line_col


class TestFindAll(unittest.TestCase):
    def test_empty_query(self):
        self.assertEqual(find_all("abc", ""), [])

    def test_no_match(self):
        self.assertEqual(find_all("abc", "d"), [])

    def test_simple_match(self):
        self.assertEqual(find_all("hello world", "world"), [(6, 11)])

    def test_multiple_matches(self):
        self.assertEqual(find_all("abcabc", "abc"), [(0, 3), (3, 6)])

    def test_overlapping_matches(self):
        # 'аа' в 'ааа' должно найтись 2 раза (на индексах 0 и 1)
        self.assertEqual(find_all("ааа", "аа"), [(0, 2), (1, 3)])

    def test_case_insensitive(self):
        self.assertEqual(find_all("Hello hello", "hello", nocase=True), [(0, 5), (6, 11)])

    def test_case_sensitive(self):
        self.assertEqual(find_all("Hello hello", "hello", nocase=False), [(6, 11)])


class TestGetLineCol(unittest.TestCase):
    def test_first_line(self):
        self.assertEqual(get_line_col("abc", 0), (1, 1))
        self.assertEqual(get_line_col("abc", 2), (1, 3))

    def test_second_line(self):
        text = "abc\ndef"
        # Индекс 4 - это 'd' (после \n)
        self.assertEqual(get_line_col(text, 4), (2, 1))
        # Индекс 6 - это 'f'
        self.assertEqual(get_line_col(text, 6), (2, 3))

    def test_empty_text(self):
        self.assertEqual(get_line_col("", 0), (1, 1))


if __name__ == '__main__':
    unittest.main()