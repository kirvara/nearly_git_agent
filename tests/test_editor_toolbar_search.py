# -*- coding: utf-8 -*-
"""Тесты поиска в редакторе: отсутствие рекурсии между ядром и GUI.

Проверяем EditableController.toggle_search с мок-тулбаром:
- show=True -> show_search один раз;
- show=False -> hide_search один раз;
- show=None -> переключает по _search_visible;
- повторные вызовы не уходят в рекурсию.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.editor.editable import EditableController


class _FakeToolbar:
    """Мок тулбара: считает вызовы show_search/hide_search."""

    def __init__(self):
        """Инициализировать счётчики."""
        self.show_calls = 0
        self.hide_calls = 0

    def show_search(self):
        """Имитация показа панели."""
        self.show_calls += 1

    def hide_search(self):
        """Имитация скрытия панели."""
        self.hide_calls += 1

    def get_search_query(self):
        """Пустой запрос (не используется в этих тестах)."""
        return ''

    def get_line_number(self):
        """Пустая строка (не используется в этих тестах)."""
        return ''


class _FakePanel:
    """Мок панели (не используется в тестах поиска)."""


class _FakeStatus:
    """Мок статуса (не используется в тестах поиска)."""


class _FakeGui:
    """Мок gui (не используется в тестах поиска)."""


class TestSearchToggle(unittest.TestCase):
    """Проверка toggle_search без рекурсии."""

    def _make(self):
        """Собрать контроллер с моками."""
        tb = _FakeToolbar()
        ctl = EditableController(tb, _FakePanel(), _FakeStatus(), _FakeGui())
        return tb, ctl

    def test_toggle_search_show(self):
        """show=True вызывает show_search ровно один раз."""
        tb, ctl = self._make()
        ctl.toggle_search(True)
        self.assertEqual(tb.show_calls, 1)
        self.assertEqual(tb.hide_calls, 0)

    def test_toggle_search_hide(self):
        """show=False вызывает hide_search ровно один раз."""
        tb, ctl = self._make()
        ctl.toggle_search(False)
        self.assertEqual(tb.show_calls, 0)
        self.assertEqual(tb.hide_calls, 1)

    def test_toggle_search_none_flips(self):
        """show=None переключает: сначала показать, потом скрыть."""
        tb, ctl = self._make()
        ctl.toggle_search(None)
        self.assertEqual(tb.show_calls, 1)
        self.assertEqual(tb.hide_calls, 0)
        ctl.toggle_search(None)
        self.assertEqual(tb.show_calls, 1)
        self.assertEqual(tb.hide_calls, 1)

    def test_toggle_search_no_recursion(self):
        """Повторный вызов не уходит в рекурсию (счётчик стабилен)."""
        tb, ctl = self._make()
        ctl.toggle_search(True)
        ctl.toggle_search(True)
        self.assertEqual(tb.show_calls, 2)
        self.assertEqual(tb.hide_calls, 0)


if __name__ == '__main__':
    unittest.main()