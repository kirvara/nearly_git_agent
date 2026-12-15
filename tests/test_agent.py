"""
Тесты для модуля core.agent.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def test_help_includes_git_commands(self):
        """'помощь' содержит новые git-команды."""
        result = self.agent.execute('помощь')
        self.assertIn('git-статус', result)
        self.assertIn('git-лог', result)
        self.assertIn('git-диф', result)

    def test_help_includes_open_command(self):
        """'помощь' содержит команду 'открой'."""
        result = self.agent.execute('помощь')
        self.assertIn('открой', result)

    def test_help_includes_commit_command(self):
        """'помощь' содержит команду 'коммит'."""
        result = self.agent.execute('помощь')
        self.assertIn('коммит', result)

    def test_help_includes_propose_commit_command(self):
        """'помощь' содержит команду 'предложи-коммит'."""
        result = self.agent.execute('помощь')
        self.assertIn('предложи-коммит', result)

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
        result = self.agent.execute('покажи main.py')
        self.assertIn('NearlyGitAgent', result)

    def test_open_without_argument(self):
        """'открой' без аргумента — подсказка."""
        result = self.agent.execute('открой')
        self.assertIn('Использование', result)

    def test_open_nonexistent_file(self):
        """'открой' несуществующий файл — ошибка."""
        result = self.agent.execute('открой этот_файл_не_существует_12345.txt')
        self.assertIn('Файл не найден', result)

    def test_open_existing_file_starts_notepad(self):
        """'открой' существующий файл — запускает notepad (Popen замокан)."""
        with patch('core.agent.subprocess.Popen') as mock_popen:
            result = self.agent.execute('открой main.py')
        self.assertIn('Открываю', result)
        mock_popen.assert_called_once()
        args = mock_popen.call_args[0][0]
        self.assertEqual(args[0], 'notepad')
        self.assertEqual(args[1], 'main.py')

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

    # ---- Тесты git-команд ----

    def test_git_status(self):
        """'git-статус' возвращает статус."""
        result = self.agent.execute('git-статус')
        # В чистом репозитории — 'Изменений нет' или вывод git status
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)

    def test_git_log_default(self):
        """'git-лог' без аргумента — последние 10 коммитов."""
        result = self.agent.execute('git-лог')
        self.assertIsInstance(result, str)
        # Должен быть хотя бы один хэш (7-символьный)
        self.assertIn(' ', result)

    def test_git_log_with_number(self):
        """'git-лог 3' — 3 коммита."""
        result = self.agent.execute('git-лог 3')
        self.assertIsInstance(result, str)
        lines = result.strip().split('\n')
        self.assertLessEqual(len(lines), 3)

    def test_git_log_invalid_number(self):
        """'git-лог abc' — ошибка."""
        result = self.agent.execute('git-лог abc')
        self.assertIn('Неверное число', result)

    def test_git_diff(self):
        """'git-диф' возвращает diff или 'Изменений нет'."""
        result = self.agent.execute('git-диф')
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)

    # ---- Тесты команды коммит ----

    def test_commit_without_argument(self):
        """'коммит' без аргумента — подсказка."""
        result = self.agent.execute('коммит')
        self.assertIn('Использование', result)

    # ---- Тесты команды предложи-коммит ----

    def test_propose_commit_no_changes(self):
        """'предложи-коммит' без изменений — 'Изменений нет'."""
        with patch('core.agent.git_ops.git_diff') as mock_diff:
            mock_diff.return_value = {
                'success': True,
                'stdout': '',
                'stderr': '',
                'returncode': 0
            }
            result = self.agent.execute('предложи-коммит')
        self.assertIn('Изменений нет', result)

    def test_propose_commit_ollama_error(self):
        """'предложи-коммит' с недоступной Ollama — ошибка."""
        with patch('core.agent.git_ops.git_diff') as mock_diff, \
             patch('core.agent.ollama_client.generate_commit_proposal') as mock_gen:
            mock_diff.return_value = {
                'success': True,
                'stdout': 'diff --git a/x b/x\n...',
                'stderr': '',
                'returncode': 0
            }
            mock_gen.return_value = None
            result = self.agent.execute('предложи-коммит')
        self.assertIn('Ошибка', result)

    def test_propose_commit_success(self):
        """'предложи-коммит' с успешным ответом — собирает текст."""
        model_response = (
            "TYPE: feat\n"
            "SCOPE: gui\n"
            "SUBJECT: новая кнопка\n"
            "BODY: Добавлена кнопка.\n"
            "EXPLANATION: Изменения в ui/gui.py.\n"
        )
        with patch('core.agent.git_ops.git_diff') as mock_diff, \
             patch('core.agent.ollama_client.generate_commit_proposal') as mock_gen:
            mock_diff.return_value = {
                'success': True,
                'stdout': 'diff --git a/x b/x\n...',
                'stderr': '',
                'returncode': 0
            }
            mock_gen.return_value = model_response
            result = self.agent.execute('предложи-коммит')
        self.assertIn('Предложение коммита', result)
        self.assertIn('feat(gui): новая кнопка', result)
        self.assertIn('Добавлена кнопка', result)
        self.assertIn('Изменения в ui/gui.py', result)


class TestCommitReal(unittest.TestCase):
    """Коммит в реальном tmp-репозитории: барьер и запись коммита.

    Временный репозиторий на каждый тест, cwd переключается на него,
    git вызывается по-настоящему. Проверяем фактическое состояние
    репозитория, а не вызовы моков.
    """

    def setUp(self):
        """Создать tmp-репозиторий и агента внутри него."""
        self._old_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / 'repo'
        self.repo.mkdir()
        self._git('init')
        self._git('config', 'user.name', 'Test')
        self._git('config', 'user.email', 'test@example.com')
        os.chdir(self.repo)
        self.agent = Agent()

    def tearDown(self):
        """Вернуть cwd и удалить tmp-репозиторий."""
        os.chdir(self._old_cwd)
        self.tmp.cleanup()

    # -- Хелперы -------------------------------------------------------

    def _git(self, *args):
        """Вызвать git в tmp-репозитории; при ошибке — RuntimeError."""
        result = subprocess.run(
            ['git', *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)}: {result.stderr.strip()}"
            )
        return result.stdout

    def _stage_file(self):
        """Создать и проиндексировать файл, чтобы коммит был возможен."""
        (self.repo / 'a.txt').write_text('x', encoding='utf-8')
        self._git('add', 'a.txt')

    def _head_hash(self):
        """Хеш текущего HEAD (до первого коммита — пустая строка)."""
        result = subprocess.run(
            ['git', 'log', '-1', '--pretty=%H'],
            cwd=self.repo,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        return result.stdout.strip() if result.returncode == 0 else ''

    def _head_subject(self):
        """Subject последнего коммита."""
        return self._git('log', '-1', '--pretty=%s').strip()

    # -- Реальный коммит ----------------------------------------------

    def test_commit_with_body_creates_commit(self):
        """'коммит <текст с телом>' реально создаёт коммит."""
        self._stage_file()
        message = (
            'feat(git): проверить настоящий коммит\n\n'
            'Реализован сквозной прогон от команды до git.\n'
            'Тело присутствует, барьер RequireBody пропускает.'
        )
        result = self.agent.execute(f'коммит {message}')
        self.assertEqual(
            self._head_subject(), 'feat(git): проверить настоящий коммит'
        )
        self.assertIn('feat(git): проверить настоящий коммит', result)

    def test_commit_empty_body_blocked(self):
        """Пустое тело — барьер блокирует, HEAD не сдвинулся."""
        self._stage_file()
        before = self._head_hash()
        result = self.agent.execute('коммит feat(git): пустое тело')
        self.assertEqual(self._head_hash(), before)
        self.assertIn('Ошибка', result)

    def test_commit_error_no_changes(self):
        """Тело есть, но индекс пуст — git возвращает ошибку."""
        message = (
            'feat(git): тест ошибки без изменений\n\n'
            'Реализована проверка ошибки git на пустом индексе.\n'
            'Репозиторий создан без проиндексированных файлов.'
        )
        result = self.agent.execute(f'коммит {message}')
        self.assertIn('Ошибка', result)


class TestBusyContext(unittest.TestCase):
    """Тесты флага занятости agent.busy / busy_context."""

    def setUp(self):
        self.agent = Agent()

    # -- Начальное состояние ------------------------------------------

    def test_initially_not_busy(self):
        """Свежий агент не занят."""
        self.assertFalse(self.agent.busy)

    def test_initially_empty_labels(self):
        """Список меток пуст."""
        self.assertEqual(self.agent.busy_labels, [])

    # -- Один контекст -------------------------------------------------

    def test_busy_inside_context(self):
        """Внутри busy_context — busy=True."""
        with self.agent.busy_context('тест'):
            self.assertTrue(self.agent.busy)

    def test_not_busy_after_context(self):
        """После выхода — busy=False."""
        with self.agent.busy_context('тест'):
            pass
        self.assertFalse(self.agent.busy)

    def test_label_added_and_removed(self):
        """Метка появляется внутри, исчезает после."""
        with self.agent.busy_context('архив'):
            self.assertEqual(self.agent.busy_labels, ['архив'])
        self.assertEqual(self.agent.busy_labels, [])

    # -- Вложенность ---------------------------------------------------

    def test_nested_contexts(self):
        """Вложенные контексты: busy=True до выхода из внешнего."""
        with self.agent.busy_context('внешний'):
            with self.agent.busy_context('внутренний'):
                self.assertTrue(self.agent.busy)
            # вышли из внутреннего — внешний ещё жив
            self.assertTrue(self.agent.busy)
            self.assertEqual(self.agent.busy_labels, ['внешний'])
        self.assertFalse(self.agent.busy)

    def test_two_labels_inside_nested(self):
        """Обе метки видны, пока оба контекста активны."""
        with self.agent.busy_context('архив'):
            with self.agent.busy_context('генерация'):
                labels = self.agent.busy_labels
                self.assertIn('архив', labels)
                self.assertIn('генерация', labels)

    # -- Исключения ----------------------------------------------------

    def test_exception_resets_busy(self):
        """Исключение внутри контекста — busy всё равно сбрасывается."""
        try:
            with self.agent.busy_context('тест'):
                raise RuntimeError('boom')
        except RuntimeError:
            pass
        self.assertFalse(self.agent.busy)

    def test_exception_in_nested_resets_only_inner(self):
        """Исключение во вложенном — внешний контекст жив."""
        with self.agent.busy_context('внешний'):
            try:
                with self.agent.busy_context('внутренний'):
                    raise RuntimeError('boom')
            except RuntimeError:
                pass
            self.assertTrue(self.agent.busy)
            self.assertEqual(self.agent.busy_labels, ['внешний'])
        self.assertFalse(self.agent.busy)

    # -- Возврат управления --------------------------------------------

    def test_context_yields_control(self):
        """Внутри контекста можно работать; результат доступен снаружи."""
        result = None
        with self.agent.busy_context('работа'):
            result = 42
        self.assertEqual(result, 42)

    # -- Независимость от running --------------------------------------

    def test_busy_independent_of_running(self):
        """busy и running — независимые атрибуты."""
        self.assertTrue(self.agent.running)
        self.assertFalse(self.agent.busy)
        with self.agent.busy_context('тест'):
            self.assertTrue(self.agent.running)
            self.assertTrue(self.agent.busy)
        self.assertTrue(self.agent.running)
        self.assertFalse(self.agent.busy)

    # -- Копия меток ---------------------------------------------------

    def test_busy_labels_returns_copy(self):
        """busy_labels — копия, изменение не влияет на агента."""
        with self.agent.busy_context('архив'):
            labels = self.agent.busy_labels
            labels.append('мусор')
            # внутри всё ещё одна метка
            self.assertEqual(self.agent.busy_labels, ['архив'])
        self.assertEqual(self.agent.busy_labels, [])


if __name__ == '__main__':
    unittest.main()
