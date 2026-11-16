# -*- coding: utf-8 -*-
"""
Тесты для модуля core.commit_helper.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.commit_helper import parse_commit_proposal


class TestParseCommitProposal(unittest.TestCase):
    """Тесты парсера ответа модели."""

    def test_full_response(self):
        """Полный ответ со всеми полями."""
        text = (
            "TYPE: feat\n"
            "SCOPE: gui\n"
            "SUBJECT: вкладка «Git» — панель коммита\n"
            "BODY: Перестроена панель коммита. Добавлены счётчики.\n"
            "EXPLANATION: Изменения касаются ui/git_tab.py и ui/gui.py.\n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['type'], 'feat')
        self.assertEqual(result['scope'], 'gui')
        self.assertEqual(result['subject'], 'вкладка «Git» — панель коммита')
        self.assertIn('Перестроена', result['body'])
        self.assertIn('ui/git_tab.py', result['explanation'])
        self.assertEqual(
            result['subject_full'],
            'feat(gui): вкладка «Git» — панель коммита'
        )

    def test_empty_scope(self):
        """Пустой scope — заголовок без скобок."""
        text = (
            "TYPE: fix\n"
            "SCOPE: \n"
            "SUBJECT: исправить ошибку\n"
            "BODY: \n"
            "EXPLANATION: незначительно\n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['type'], 'fix')
        self.assertEqual(result['scope'], '')
        self.assertEqual(result['subject_full'], 'fix: исправить ошибку')

    def test_unknown_type_normalized(self):
        """Неизвестный тип нормализуется в chore."""
        text = (
            "TYPE: нечто\n"
            "SCOPE: core\n"
            "SUBJECT: что-то\n"
            "BODY: \n"
            "EXPLANATION: \n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['type'], 'chore')

    def test_type_uppercase_normalized(self):
        """Тип в верхнем регистре нормализуется в нижний."""
        text = (
            "TYPE: FEAT\n"
            "SCOPE: gui\n"
            "SUBJECT: что-то\n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['type'], 'feat')

    def test_scope_known_with_spaces_normalized(self):
        """Известный scope с пробелами приводится к нижнему регистру и матчится."""
        text = (
            "TYPE: feat\n"
            "SCOPE: Git Tab\n"
            "SUBJECT: что-то\n"
        )
        result = parse_commit_proposal(text)
        # 'git tab' -> 'git-tab' -> мягкое совпадение с 'git'
        self.assertEqual(result['scope'], 'git')

    def test_scope_unknown_dropped(self):
        """Незнакомый scope отбрасывается (лучше пусто, чем мусор)."""
        text = (
            "TYPE: feat\n"
            "SCOPE: my module\n"
            "SUBJECT: что-то\n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['scope'], '')

    def test_multiline_body(self):
        """Многострочное тело — все строки собираются."""
        text = (
            "TYPE: feat\n"
            "SCOPE: gui\n"
            "SUBJECT: тест\n"
            "BODY: Первая строка.\n"
            "Вторая строка.\n"
            "Третья строка.\n"
            "EXPLANATION: кратко\n"
        )
        result = parse_commit_proposal(text)
        self.assertIn('Первая строка', result['body'])
        self.assertIn('Вторая строка', result['body'])
        self.assertIn('Третья строка', result['body'])
        self.assertNotIn('EXPLANATION', result['body'])

    def test_empty_input(self):
        """Пустой ввод — все поля пустые."""
        result = parse_commit_proposal('')
        self.assertEqual(result['type'], '')
        self.assertEqual(result['subject'], '')
        self.assertEqual(result['subject_full'], '')

    def test_none_input(self):
        """None — все поля пустые, без исключения."""
        result = parse_commit_proposal(None)
        self.assertEqual(result['type'], '')
        self.assertEqual(result['subject_full'], '')

    def test_garbage_before_markers(self):
        """Мусор до маркеров игнорируется."""
        text = (
            "Вот мой ответ:\n"
            "\n"
            "TYPE: docs\n"
            "SCOPE: core\n"
            "SUBJECT: обновить документацию\n"
        )
        result = parse_commit_proposal(text)
        self.assertEqual(result['type'], 'docs')
        self.assertEqual(result['subject'], 'обновить документацию')


if __name__ == '__main__':
    unittest.main()