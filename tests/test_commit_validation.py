# -*- coding: utf-8 -*-
"""Тесты валидации формы коммита (core.commit_validation).

Чистые функции, без tkinter и без git.
"""

import unittest

from core.commit_validation import (
    BODY_LINE_MAX,
    SUBJECT_MAX,
    check_infinitive,
    validate_commit_message,
)


class TestValidateCommitMessage(unittest.TestCase):
    """Длина заголовка и строк тела — блокирующие ошибки."""

    def test_valid_short(self):
        self.assertEqual(validate_commit_message('добавить', ''), [])

    def test_subject_exactly_max(self):
        s = 'a' * SUBJECT_MAX
        self.assertEqual(validate_commit_message(s, ''), [])

    def test_subject_over_max(self):
        s = 'a' * (SUBJECT_MAX + 1)
        errors = validate_commit_message(s, '')
        self.assertEqual(len(errors), 1)
        self.assertIn(str(SUBJECT_MAX), errors[0])

    def test_body_line_exactly_max(self):
        line = 'b' * BODY_LINE_MAX
        self.assertEqual(validate_commit_message('добавить', line), [])

    def test_body_line_over_max(self):
        line = 'b' * (BODY_LINE_MAX + 1)
        errors = validate_commit_message('добавить', line)
        self.assertEqual(len(errors), 1)
        self.assertIn('Строка 1', errors[0])

    def test_body_empty_lines_skipped(self):
        body = 'коротко\n\n\n' + 'c' * (BODY_LINE_MAX + 1)
        errors = validate_commit_message('добавить', body)
        self.assertEqual(len(errors), 1)
        self.assertIn('Строка 4', errors[0])

    def test_body_multiple_long_lines(self):
        body = 'x' * (BODY_LINE_MAX + 1) + '\n' + 'y' * (BODY_LINE_MAX + 1)
        errors = validate_commit_message('добавить', body)
        self.assertEqual(len(errors), 2)

    def test_cyrillic_counted_as_chars_not_bytes(self):
        # 50 кириллических символов = 100 байт UTF-8, но 50 символов.
        s = 'я' * SUBJECT_MAX
        self.assertEqual(validate_commit_message(s, ''), [])


class TestCheckInfinitive(unittest.TestCase):
    """Предупреждения по инфинитиву (не блокируют)."""

    def test_infinitive_ok(self):
        for s in ('добавить', 'исправить', 'есть', 'дать', 'мыть',
                  'добавиться', 'печь'):
            self.assertEqual(check_infinitive(s), [], f'subject={s!r}')

    def test_latin_skipped(self):
        for s in ('add', 'fix', 'update'):
            self.assertEqual(check_infinitive(s), [], f'subject={s!r}')

    def test_base_past_tense(self):
        warns = check_infinitive('добавил')
        self.assertEqual(len(warns), 1)
        self.assertIn('не инфинитив', warns[0])

    def test_base_participle(self):
        warns = check_infinitive('исправлено')
        self.assertEqual(len(warns), 1)

    def test_heuristic_third_person(self):
        # 'пишет' нет в базе, ловится эвристикой по окончанию -ет.
        warns = check_infinitive('пишет')
        self.assertEqual(len(warns), 1)
        self.assertIn('Похоже', warns[0])

    def test_heuristic_past_female(self):
        warns = check_infinitive('добавила')
        self.assertEqual(len(warns), 1)

    def test_nouns_on_t_are_not_flagged(self):
        # «путь», «сеть», «мать» заканчиваются на -ть и исключены
        # как инфинитивные окончания — претензий быть не должно.
        for s in ('путь', 'сеть', 'мать'):
            self.assertEqual(check_infinitive(s), [], f'subject={s!r}')

    def test_empty_subject(self):
        self.assertEqual(check_infinitive(''), [])
        self.assertEqual(check_infinitive('   '), [])


if __name__ == '__main__':
    unittest.main()