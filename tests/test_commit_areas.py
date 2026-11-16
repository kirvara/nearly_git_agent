# -*- coding: utf-8 -*-
"""Тесты для core/commit_areas.py.

Проверяется get_areas: приоритет settings['commit_areas'],
fallback на DEFAULT_AREAS, фильтрация не-строк.
Чистая функция, Tk не нужен.
"""

import unittest

from core.commit_areas import (
    DEFAULT_AREAS,
    get_areas,
    is_valid_scope,
    remember_scope,
)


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

class TestIsValidScope(unittest.TestCase):
    """Валидация scope: только [a-z0-9_-], пустая строка валидна."""

    def test_empty_string(self):
        """Пустая строка валидна — scope необязателен."""
        self.assertTrue(is_valid_scope(''))

    def test_none(self):
        """None трактуется как пустая строка — валидна."""
        self.assertTrue(is_valid_scope(None))

    def test_not_string(self):
        """Не-строка — невалидна."""
        self.assertFalse(is_valid_scope(123))
        self.assertFalse(is_valid_scope([]))
        self.assertFalse(is_valid_scope({}))

    def test_simple_lowercase(self):
        """Простое слово строчными — валидно."""
        self.assertTrue(is_valid_scope('git'))
        self.assertTrue(is_valid_scope('ui'))
        self.assertTrue(is_valid_scope('core'))
        self.assertTrue(is_valid_scope('archive'))

    def test_digits(self):
        """Цифры допустимы."""
        self.assertTrue(is_valid_scope('v2'))
        self.assertTrue(is_valid_scope('2fa'))
        self.assertTrue(is_valid_scope('123'))

    def test_underscore(self):
        """Подчёркивание допустимо."""
        self.assertTrue(is_valid_scope('my_scope'))
        self.assertTrue(is_valid_scope('a_b_c'))

    def test_hyphen(self):
        """Дефис допустим."""
        self.assertTrue(is_valid_scope('git-commit'))
        self.assertTrue(is_valid_scope('syntax-check'))
        self.assertTrue(is_valid_scope('a-b-c'))

    def test_mixed(self):
        """Смесь допустимых символов — валидно."""
        self.assertTrue(is_valid_scope('git-commit_v2'))

    def test_uppercase_rejected(self):
        """Заглавные буквы — невалидно."""
        self.assertFalse(is_valid_scope('UI'))
        self.assertFalse(is_valid_scope('Git'))
        self.assertFalse(is_valid_scope('CORE'))

    def test_cyrillic_rejected(self):
        """Кириллица — невалидно."""
        self.assertFalse(is_valid_scope('гит'))
        self.assertFalse(is_valid_scope('тест'))
        self.assertFalse(is_valid_scope('модуль'))

    def test_space_rejected(self):
        """Пробел — невалидно."""
        self.assertFalse(is_valid_scope('git commit'))
        self.assertFalse(is_valid_scope(' git'))
        self.assertFalse(is_valid_scope('git '))

    def test_special_chars_rejected(self):
        """Спецсимволы — невалидно (защита от инъекций)."""
        self.assertFalse(is_valid_scope('git;rm'))
        self.assertFalse(is_valid_scope('git|rm'))
        self.assertFalse(is_valid_scope('git$'))
        self.assertFalse(is_valid_scope('git`'))
        self.assertFalse(is_valid_scope('git(commit)'))
        self.assertFalse(is_valid_scope('git.commit'))
        self.assertFalse(is_valid_scope('git/commit'))
        self.assertFalse(is_valid_scope('git!'))
        self.assertFalse(is_valid_scope('git@'))

class TestRememberScope(unittest.TestCase):
    """remember_scope: добавление в историю с проверками."""

    def test_adds_new_scope(self):
        """Новый валидный scope добавляется."""
        s = {'commit_areas': ['ui', 'core']}
        self.assertTrue(remember_scope(s, 'git'))
        self.assertIn('git', s['commit_areas'])

    def test_returns_false_if_already_present(self):
        """Уже есть — не добавляется, False."""
        s = {'commit_areas': ['ui', 'core', 'git']}
        self.assertFalse(remember_scope(s, 'git'))
        self.assertEqual(s['commit_areas'].count('git'), 1)

    def test_returns_false_for_invalid(self):
        """Невалидный scope — не добавляется."""
        s = {'commit_areas': ['ui']}
        self.assertFalse(remember_scope(s, 'UI'))
        self.assertFalse(remember_scope(s, 'гит'))
        self.assertFalse(remember_scope(s, 'git commit'))
        self.assertNotIn('UI', s['commit_areas'])
        self.assertNotIn('гит', s['commit_areas'])

    def test_returns_false_for_empty(self):
        """Пустой scope — не добавляется."""
        s = {'commit_areas': ['ui']}
        self.assertFalse(remember_scope(s, ''))
        self.assertFalse(remember_scope(s, '   '))

    def test_returns_false_for_non_string(self):
        """Не-строка — не добавляется."""
        s = {'commit_areas': ['ui']}
        self.assertFalse(remember_scope(s, 123))
        self.assertFalse(remember_scope(s, None))

    def test_returns_false_for_not_dict_settings(self):
        """settings не dict — False, без исключений."""
        self.assertFalse(remember_scope(None, 'git'))
        self.assertFalse(remember_scope('str', 'git'))
        self.assertFalse(remember_scope([], 'git'))

    def test_strips_whitespace(self):
        """Пробелы по краям обрезаются."""
        s = {'commit_areas': ['ui']}
        self.assertTrue(remember_scope(s, '  git  '))
        self.assertIn('git', s['commit_areas'])
        self.assertNotIn('  git  ', s['commit_areas'])

    def test_sorts_list(self):
        """Список сортируется по алфавиту."""
        s = {'commit_areas': ['ui', 'core']}
        remember_scope(s, 'archive')
        remember_scope(s, 'git')
        self.assertEqual(s['commit_areas'], ['archive', 'core', 'git', 'ui'])

    def test_no_duplicates(self):
        """Повторное добавление не плодит дубликаты."""
        s = {'commit_areas': ['ui']}
        remember_scope(s, 'git')
        remember_scope(s, 'git')
        remember_scope(s, 'git')
        self.assertEqual(s['commit_areas'].count('git'), 1)

    def test_uses_default_when_no_settings_key(self):
        """Если ключа commit_areas нет — берётся DEFAULT_AREAS + новый."""
        s = {}
        self.assertTrue(remember_scope(s, 'custom-zone'))
        self.assertIn('custom-zone', s['commit_areas'])
        # DEFAULT_AREAS тоже попали (потому что get_areas вернул их)
        self.assertIn('ui', s['commit_areas'])
        self.assertIn('core', s['commit_areas'])

if __name__ == '__main__':
    unittest.main()