# -*- coding: utf-8 -*-
"""
Основной класс агента NearlyGitAgent.

Обрабатывает команды пользователя, маршрутизирует их к модулям:
- file_ops — работа с файлами
- shell_ops — запуск команд
- ollama_client — запросы к модели
- git_ops — git-операции
"""

from core import file_ops
from core import shell_ops
from core import ollama_client
from core import git_ops


class Agent:
    """Агент NearlyGitAgent. Обрабатывает команды пользователя."""

    def __init__(self, cwd=None):
        """
        Инициализация агента.
        
        Параметры:
        - cwd: рабочая директория (по умолчанию — текущая)
        """
        self.cwd = cwd
        self.running = True

    def execute(self, user_input):
        """
        Обработать ввод пользователя.
        
        Возвращает строку с результатом.
        """
        text = user_input.strip()
        if not text:
            return ''

        # Разбор команды
        parts = text.split(maxsplit=1)
        command = parts[0].lower()
        argument = parts[1] if len(parts) > 1 else ''

        # Маршрутизация
        if command == 'помощь':
            return self.cmd_help()
        elif command == 'покажи':
            return self.cmd_show(argument)
        elif command == 'измени':
            return self.cmd_edit(argument)
        elif command == 'запусти':
            return self.cmd_run(argument)
        elif command == 'обнови-коммит':
            return self.cmd_amend(argument)
        elif command == 'выход':
            self.running = False
            return 'До встречи!'
        else:
            return f'Неизвестная команда: {command}\nВведите "помощь" для списка команд.'

    def cmd_help(self):
        """Список команд."""
        return (
            'Доступные команды:\n'
            '  помощь                       — этот список\n'
            '  покажи <файл>                — показать содержимое файла\n'
            '  измени <файл> <что>          — изменить файл (через Ollama)\n'
            '  запусти <команда>            — запустить shell-команду\n'
            '  обнови-коммит <текст>        — изменить сообщение последнего коммита\n'
            '  выход                        — выйти из агента'
        )

    def cmd_show(self, argument):
        """Показать содержимое файла."""
        if not argument:
            return 'Использование: покажи <файл>'
        content = file_ops.read_file(argument)
        if content is None:
            return f'Не удалось прочитать файл: {argument}'
        return content

    def cmd_edit(self, argument):
        """Изменить файл через Ollama."""
        parts = argument.split(maxsplit=1)
        if len(parts) < 2:
            return 'Использование: измени <файл> <что изменить>'

        file_path, instruction = parts
        if not file_ops.file_exists(file_path):
            return f'Файл не найден: {file_path}'

        content = file_ops.read_file(file_path)
        if content is None:
            return f'Не удалось прочитать файл: {file_path}'

        prompt = (
            f'Файл: {file_path}\n\n'
            f'Содержимое:\n{content}\n\n'
            f'Задача: {instruction}\n\n'
            f'Верни ТОЛЬКО новое содержимое файла, без пояснений.'
        )

        new_content = ollama_client.chat(prompt)
        if new_content is None:
            return 'Ошибка при обращении к Ollama'

        if file_ops.write_file(file_path, new_content):
            return f'Файл обновлён: {file_path}'
        return f'Ошибка записи: {file_path}'

    def cmd_run(self, argument):
        """Запустить shell-команду."""
        if not argument:
            return 'Использование: запусти <команда>'
        result = shell_ops.run_command(argument, cwd=self.cwd)
        output = ''
        if result['stdout']:
            output += result['stdout']
        if result['stderr']:
            output += '\n[stderr]\n' + result['stderr']
        if not output:
            output = f"Команда выполнена (код {result['returncode']})"
        return output

    def cmd_amend(self, argument):
        """Изменить сообщение последнего коммита."""
        if not argument:
            return 'Использование: обнови-коммит <новый текст>'
        result = git_ops.amend_commit_message(argument, cwd=self.cwd)
        if result['success']:
            return 'Сообщение коммита обновлено'
        return f"Ошибка: {result['stderr']}"