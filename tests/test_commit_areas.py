# -*- coding: utf-8 -*-
"""Тесты для core/commit_areas.py.

Проверяется get_areas: приоритет settings['commit_areas'],
fallback на DEFAULT_AREAS, фильтрация не-строк.
Чистая функция, Tk не нужен.
"""

import unittest

from core.commit_areas import DEFAULT_AREAS, get_areas


class TestGetAreasDefaults(unittest.TestCase):
    """Fallback на DEFAULT_AREAS."""

    def test_empty_settings(self):
        self.assertEqual(get_areas({}), list(DEFAULT_AREAS))

    def test_none_settings(self):
        self.assertEqual(get_areas(None), list(DEFAULT_AREAS))

    def test_not_dict(self):
        self.assertEqual(get_areas('строка'), list(DEFAULT_AREAS))

    def test_no_key(self):
        self.assertEqual(
            get_areas({'other_key': 'value'}),
            list(DEFAULT_AREAS),
        )

    def test_empty_list(self):
        self.assertEqual(
            get_areas({'commit_areas': []}),
            list(DEFAULT_AREAS),
        )

    def test_not_list(self):
        self.assertEqual(
            get_areas({'commit_areas': 'ui,core'}),
            list(DEFAULT_AREAS),
        )

    def test_only_non_strings(self):
        self.assertEqual(
            get_areas({'commit_areas': [1, None, True]}),
            list(DEFAULT_AREAS),
        )


class TestGetAreasFromSettings(unittest.TestCase):
    """Использование settings['commit_areas']."""

    def test_simple_list(self):
        self.assertEqual(
            get_areas({'commit_areas': ['a', 'b']}),
            ['a', 'b'],
        )

    def test_filters_non_strings(self):
        self.assertEqual(
            get_areas({'commit_areas': ['a', 1, None, 'b']}),
            ['a', 'b'],
        )

    def test_filters_empty_strings(self):
        self.assertEqual(
            get_areas({'commit_areas': ['a', '', '  ', 'b']}),
            ['a', 'b'],
        )

    def test_strips_whitespace(self):
        self.assertEqual(
            get_areas({'commit_areas': ['  a  ', ' b']}),
            ['a', 'b'],
        )

    def test_returns_copy_not_reference(self):
        source = ['a', 'b']
        result = get_areas({'commit_areas': source})
        result.append('c')
        self.assertEqual(source, ['a', 'b'])


class TestDefaultAreas(unittest.TestCase):
    """Сам дефолтный список."""

    def test_is_tuple(self):
        self.assertIsInstance(DEFAULT_AREAS, tuple)

    def test_not_empty(self):
        self.assertGreater(len(DEFAULT_AREAS), 0)

    def test_all_strings(self):
        for area in DEFAULT_AREAS:
            self.assertIsInstance(area, str)

    def test_contains_core_ui_tests(self):
        for area in ('ui', 'core', 'tests'):
            self.assertIn(area, DEFAULT_AREAS)


if __name__ == '__main__':
    unittest.main()