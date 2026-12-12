# core/agent.py
"""
Основной класс агента NearlyGitAgent.

Обрабатывает команды пользователя, маршрутизирует их к модулям:
- file_ops — работа с файлами
- shell_ops — запуск команд
- ollama_client — запросы к модели
- git_ops — git-операции
- commit_helper — разбор ответа модели на поля коммита

Флаг занятости (busy):
- agent.busy_context(label) — контекстный менеджер для долгих операций.
- Счётчик, а не bool: операции могут пересекаться (архивация + генерация).
- agent.busy (property) — True, если хоть одна операция идёт.
- Используется таймером архивации: не дёргать, пока идёт другая работа.
"""

import subprocess
from contextlib import contextmanager
from datetime import datetime

from core import commit_helper, file_ops, git_ops, ollama_client, shell_ops
from core.commit_validation import get_commit_required_errors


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

        # Счётчик активных долгих операций.
        # busy = (счётчик > 0). Счётчик, а не bool — операции могут
        # пересекаться (архивация + генерация коммита в потоках).
        self._busy_count = 0
        # Метки активных операций — для отладки и UI (что идёт сейчас).
        self._busy_labels = []

    # -- Занятость ---------------------------------------------------------

    @property
    def busy(self):
        """True, если идёт хоть одна долгая операция."""
        return self._busy_count > 0

    @property
    def busy_labels(self):
        """Список меток активных операций (копия)."""
        return list(self._busy_labels)

    @contextmanager
    def busy_context(self, label='операция'):
        """Контекстный менеджер: пометить операцию как активную.

        Использование:
            with agent.busy_context('архив'):
                ...  # долгая работа

        Счётчик увеличивается при входе, уменьшается при выходе.
        Исключение внутри не ломает учёт — finally срабатывает.

        Вложенность корректна: busy остаётся True, пока хоть один
        контекст не закрыт.
        """
        self._busy_count += 1
        self._busy_labels.append(label)
        try:
            yield
        finally:
            self._busy_count -= 1
            # Удаляем метку (по значению — если одна и та же метка
            # входит дважды, remove уберёт первую; для учёта это неважно).
            try:
                self._busy_labels.remove(label)
            except ValueError:
                pass

    # -- Маршрутизация команд ---------------------------------------------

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
        elif command == 'открой':
            return self.cmd_open(argument)
        elif command == 'измени':
            return self.cmd_edit(argument)
        elif command == 'запусти':
            return self.cmd_run(argument)
        elif command == 'обнови-коммит':
            return self.cmd_amend(argument)
        elif command == 'git':
            return self.cmd_git(argument)
        elif command == 'git-статус' or command == 'git-status':
            return self.cmd_git_status()
        elif command == 'git-лог' or command == 'git-log':
            return self.cmd_git_log(argument)
        elif command == 'git-диф' or command == 'git-diff':
            return self.cmd_git_diff()
        elif command == 'коммит':
            return self.cmd_commit(argument)
        elif command == 'предложи-коммит':
            return self.cmd_propose_commit()
        elif command == 'выход':
            self.running = False
            return 'До встречи!'
        else:
            return (
                f'Неизвестная команда: {command}\n'
                'Введите "помощь" для списка команд.'
            )

    def cmd_help(self):
        """Список команд, сгруппированный по степени опасности."""
        return (
            'Доступные команды:\n\n'
            'Безопасные (только чтение, не меняют проект)\n'
            '  помощь                       — этот список\n'
            '  покажи <файл>                — прочитать файл\n'
            '  git-статус  (git-status)     — что изменено в рабочей копии\n'
            '  git-диф     (git-diff)       — текущие изменения\n'
            '  git-лог [N] (git-log)        — последние N коммитов (по умолчанию 10)\n'
            '  git <подкоманда>             — проброс read-only git\n'
            '                                 (status, log, diff, branch, show,\n'
            '                                 blame, reflog, remote -v)\n'
            '  предложи-коммит              — предложение CC-сообщения (Ollama)\n\n'
            'Изменяющие (с предупреждением, можно отменить)\n'
            '  ⚠ открой <файл>              — открыть в Блокноте\n'
            '                                 (создаст пустой, если нет)\n'
            '                                 ВНИМАНИЕ: барьер синтаксиса\n'
            '                                 не действует!\n\n'
            'Необратимые (отменить нельзя)\n'
            '  ⛔ измени <файл> <что>         — перезаписать файл через Ollama\n'
            '  ⛔ запусти <команда>           — выполнить любую shell-команду\n'
            '  ⛔ коммит <текст>              — создать коммит со всеми изменениями\n'
            '  ⛔ обнови-коммит <текст>       — изменить сообщение\n'
            '                                 последнего коммита\n\n'
            'Прочее\n'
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

    def cmd_open(self, argument):
        """Открыть файл в Блокноте."""
        if not argument:
            return 'Использование: открой <файл>'
        if not file_ops.file_exists(argument):
            return f'Файл не найден: {argument}'
        try:
            subprocess.Popen(['notepad', argument])
            return f'Открываю: {argument}'
        except Exception as e:
            return f'Ошибка запуска Блокнота: {e}'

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

    def cmd_git(self, argument):
        """Проброс read-only git-подкоманд."""
        if not argument:
            return 'Использование: git <подкоманда> [аргументы]'

        parts = argument.split(maxsplit=1)
        subcmd = parts[0].lower()

        allowed = {
            'status', 'log', 'diff', 'branch', 'show', 'blame', 'reflog',
            'remote',
        }

        if subcmd not in allowed:
            return (f"Команда `git {subcmd}` пока не поддерживается в Консоли "
                    f"(во избежание случайных изменений).\n"
                    f"Доступны: {', '.join(sorted(allowed))}.")

        if subcmd == 'remote' and len(parts) > 1:
            if parts[1].strip() not in ('-v', '--verbose'):
                return "Разрешено только `git remote -v` (просмотр)."

        git_args = [subcmd]
        if len(parts) > 1:
            git_args.extend(parts[1].split())

        result = git_ops.run_git_args(git_args, cwd=self.cwd)
        if result['success']:
            output = result['stdout'].strip()
            return output if output else '(пусто)'
        return f"Ошибка: {result['stderr']}"

    def _now_stamp(self):
        """Текущие дата-время с поясом: 2026-11-28 09:27 +06:00."""
        now = datetime.now().astimezone()
        tz = now.strftime('%z')          # +0600
        tz = tz[:3] + ':' + tz[3:]       # +06:00
        return now.strftime('%Y-%m-%d %H:%M ') + tz

    def cmd_git_status(self):
        """Показать git status."""
        result = git_ops.git_status(cwd=self.cwd)
        if result['success']:
            output = result['stdout'].strip()
            return output if output else f'Изменений нет · {self._now_stamp()}'
        return f"Ошибка: {result['stderr']}"

    def cmd_git_log(self, argument):
        """Показать последние N коммитов."""
        n = 10
        if argument.strip():
            try:
                n = int(argument.strip())
                if n < 1:
                    n = 10
            except ValueError:
                return f'Неверное число: {argument}'
        result = git_ops.git_log(n, cwd=self.cwd)
        if result['success']:
            return result['stdout'].strip()
        return f"Ошибка: {result['stderr']}"

    def cmd_git_diff(self):
        """Показать текущие изменения."""
        result = git_ops.git_diff(cwd=self.cwd)
        if result['success']:
            output = result['stdout'].strip()
            return output if output else f'Изменений нет · {self._now_stamp()}'
        return f"Ошибка: {result['stderr']}"

    def cmd_commit(self, argument):
        """Создать коммит с полным сообщением (заголовок + тело)."""
        if not argument:
            return 'Использование: коммит <текст>'
        # Полное сообщение: заголовок и тело разделяются пустой строкой.
        if '\n\n' in argument:
            subject, body = argument.split('\n\n', 1)
            subject = subject.strip()
            body = body.strip()
        else:
            subject = argument.strip()
            body = ''
        # Барьер обязательных полей — политика командного слоя.
        errors = get_commit_required_errors(subject, body)
        if errors:
            return (
                'Ошибка: ' + ' '.join(errors) + '\n'
                'Используйте вкладку Git → «Создать коммит»: там поля '
                'заголовка и тела раздельные, со счётчиками и подсказками.'
            )
        full_message = subject + ('\n\n' + body if body else '')
        result = git_ops.git_commit(full_message, cwd=self.cwd)
        if result['success']:
            return result['stdout'].strip() or 'Коммит создан'
        return f"Ошибка: {result['stderr']}"

    def cmd_propose_commit(self):
        """Сгенерировать предложение коммита через Ollama по текущему diff."""
        # 1. Взять diff
        diff_result = git_ops.git_diff(cwd=self.cwd)
        if not diff_result['success']:
            return f"Ошибка git diff: {diff_result['stderr']}"

        diff_text = diff_result['stdout'].strip()
        if not diff_text:
            return 'Изменений нет — нечего коммитить'

        # 2. Отправить в Ollama
        raw = ollama_client.generate_commit_proposal(diff_text)
        if raw is None:
            return 'Ошибка при обращении к Ollama'

        # 3. Разобрать ответ
        parsed = commit_helper.parse_commit_proposal(raw)

        # 4. Собрать читаемый текст
        subject_full = parsed.get('subject_full', '').strip()
        body = parsed.get('body', '').strip()
        explanation = parsed.get('explanation', '').strip()

        if not subject_full:
            return (
                'Модель вернула ответ в неожиданном формате:\n\n'
                + raw
            )

        lines = ['Предложение коммита:', '']
        lines.append(f'Заголовок: {subject_full}')
        lines.append('')
        if body:
            lines.append('Тело:')
            lines.append(body)
        else:
            lines.append('Тело: (пусто)')
        lines.append('')
        if explanation:
            lines.append('Объяснение diff:')
            lines.append(explanation)
        else:
            lines.append('Объяснение diff: (пусто)')

        return '\n'.join(lines)
