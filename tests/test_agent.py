# -*- coding: utf-8 -*-
"""
Тесты для модуля core.agent.
"""

import unittest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.agent import Agent


class TestAgent(unittest.TestCase):
    """Тесты класса Agent."""

    def setUp(self):
        """Создать агента для тестов."""
        self.agent = Agent()

    def test_agent_init(self):
        """Агент создаётся, running=True."""
        self.assertTrue(self.agent.running)

    def test_empty_input(self):
        """Пустой ввод возвращает пустую строку."""
        result = self.agent.execute('')
        self.assertEqual(result, '')

    def test_whitespace_input(self):
        """Ввод из пробелов возвращает пустую строку."""
        result = self.agent.execute('   ')
        self.assertEqual(result, '')

    def test_help_command(self):
        """Команда 'помощь' возвращает список команд."""
        result = self.agent.execute('помощь')
        self.assertIn('Доступные команды', result)
        self.assertIn('покажи', result)
        self.assertIn('запусти', result)
        self.assertIn('выход', result)

    def test_unknown_command(self):
        """Неизвестная команда возвращает сообщение об ошибке."""
        result = self.agent.execute('абракадабра')
        self.assertIn('Неизвестная команда', result)

    def test_show_without_argument(self):
        """'покажи' без аргумента — подсказка."""
        result = self.agent.execute('покажи')
        self.assertIn('Использование', result)

    def test_show_nonexistent_file(self):
        """'покажи' несуществующий файл — ошибка."""
        result = self.agent.execute('покажи этот_файл_не_существует_12345.txt')
        self.assertIn('Не удалось прочитать', result)

    def test_show_existing_file(self):
        """'покажи' существующий файл — возвращает содержимое."""
        # Показать main.py (он точно есть в корне)
        result = self.agent.execute('покажи main.py')
        self.assertIn('NearlyGitAgent', result)

    def test_run_without_argument(self):
        """'запусти' без аргумента — подсказка."""
        result = self.agent.execute('запусти')
        self.assertIn('Использование', result)

    def test_run_echo(self):
        """'запусти echo test' — вывод 'test'."""
        result = self.agent.execute('запусти echo test_agent_123')
        self.assertIn('test_agent_123', result)

    def test_amend_without_argument(self):
        """'обнови-коммит' без аргумента — подсказка."""
        result = self.agent.execute('обнови-коммит')
        self.assertIn('Использование', result)

    def test_exit_command(self):
        """'выход' устанавливает running=False."""
        result = self.agent.execute('выход')
        self.assertIn('До встречи', result)
        self.assertFalse(self.agent.running)

    def test_command_case_insensitive(self):
        """Команды не зависят от регистра."""
        result = self.agent.execute('ПОМОЩЬ')
        self.assertIn('Доступные команды', result)


if __name__ == '__main__':
    unittest.main()