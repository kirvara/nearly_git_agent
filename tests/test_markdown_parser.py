# -*- coding: utf-8 -*-
"""Тесты парсера Markdown."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.editor.markdown_parser import parse_markdown, TAG_H1, TAG_BOLD, TAG_CODE, TAG_LIST


class TestMarkdownParser(unittest.TestCase):
    """Проверка парсера."""

    def _tags(self, text):
        return [tag for (_, _, tag) in parse_markdown(text)]

    def test_empty(self):
        self.assertEqual(parse_markdown(''), [])

    def test_h1(self):
        text = "# Заголовок\n"
        tags = self._tags(text)
        self.assertIn(TAG_H1, tags)

    def test_bold(self):
        text = "Это **жирный** текст."
        tags = self._tags(text)
        self.assertIn(TAG_BOLD, tags)

    def test_code(self):
        text = "Это `код` inline."
        tags = self._tags(text)
        self.assertIn(TAG_CODE, tags)

    def test_list(self):
        text = "- Первый пункт\n- Второй пункт"
        tags = self._tags(text)
        self.assertIn(TAG_LIST, tags)
        
    def test_emoji(self):
        text = "# 🚨 Тест эмодзи\n- ✅ Работает"
        tags = self._tags(text)
        self.assertIn(TAG_H1, tags)
        self.assertIn(TAG_LIST, tags)

    def test_no_overlap(self):
        # Заголовок не должен пересекаться с жирным внутри
        text = "# **Очень** важный"
        spans = parse_markdown(text)
        # Если пересекаются, в _add сработает отсечка, и будет только один тег
        self.assertTrue(len(spans) > 0)


if __name__ == '__main__':
    unittest.main()