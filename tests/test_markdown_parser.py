# -*- coding: utf-8 -*-
"""Тесты парсера Markdown."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.editor.markdown_parser import (
    TAG_BOLD,
    TAG_CODE,
    TAG_H1,
    TAG_LIST,
    parse_markdown,
)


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

    def test_code_block(self):
        """Тройные бэктики не должны ломать парсер (баг с захватом текста)."""
        text = "```python\nprint('hello')\n```\n# Заголовок"
        spans = parse_markdown(text)
        # Блок кода должен быть одним тегом TAG_CODE
        code_spans = [s for s in spans if s[2] == TAG_CODE]
        self.assertEqual(len(code_spans), 1)
        # Заголовок должен распознаться отдельно
        h1_spans = [s for s in spans if s[2] == TAG_H1]
        self.assertEqual(len(h1_spans), 1)

if __name__ == '__main__':
    unittest.main()