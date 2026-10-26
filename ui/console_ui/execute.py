"""Выполнение команд консоли: разбор, подтверждение, вызов ядра.

Единая точка диспетчеризации ввода из gui.console_input:
- помощь — из core.console.help (реестр команд, не рукописный текст);
- git <подкоманда> — через core.console.git_jobs.build_argv;
  read-only выполняется синхронно (как раньше в agent.cmd_git),
  изменяющие пока disabled (шаг 11 переведёт их на background.run_job);
- тесты — фоновый запуск через ui.console_ui.background.run_job;
- очистить — clipboard.clear_output;
- остальное — gui.agent.execute (команды агента).

Поведение 1:1 с ui/console_tab.py:
- console_clear_before_show для `покажи`;
- запись `> команда`;
- on_closing, если агент завершился.
"""

import os
import sys
import tkinter as tk

from core import git_ops
from core.console import commands as cmd_registry
from core.console import git_jobs
from core.console import help as help_mod

from ui.console_ui import background
from ui.console_ui import clipboard


def _append(gui, text):
    """Дописать текст в console_output."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def _clear(gui):
    """Очистить вывод."""
    clipboard.clear_output(gui)


def _run_tests(gui, arg):
    """Фоновая команда `тесты`."""
    project_root = getattr(gui, 'project_root', None)
    if project_root is None:
        _append(gui, 'ОШИБКА: project_root не задан\n\n')
        return

    argv = [
        sys.executable, '-m', 'unittest',
        'discover', '-s', 'tests', '-t', '.',
    ]
    background.run_job(
        gui,
        argv=argv,
        cwd=project_root,
        title='Тесты',
    )


def _run_git(gui, argument):
    """Разобрать `git <подкоманда> [аргументы]` и выполнить (read-only)."""
    if not argument:
        _append(gui, 'Использование: git <подкоманда> [аргументы]\n\n')
        return

    parts = argument.split(maxsplit=1)
    subcmd = parts[0].lower()
    rest = parts[1].split() if len(parts) > 1 else []

    ok, argv_or_msg = git_jobs.build_argv(subcmd, rest)
    if not ok:
        _append(gui, argv_or_msg + '\n\n')
        return

    # argv_or_msg == ['git', subcmd, ...]. Убираем 'git' — git_ops ждёт
    # список аргументов без самого исполняемого файла.
    git_args = argv_or_msg[1:]
    result = git_ops.run_git_args(git_args, cwd=getattr(gui, 'project_root', None))
    if result['success']:
        out = (result['stdout'] or '').strip()
        _append(gui, (out if out else '(пусто)') + '\n\n')
    else:
        _append(gui, 'Ошибка: ' + (result['stderr'] or '') + '\n\n')


def _run_help(gui):
    """Вывести помощь из реестра (не рукописный текст)."""
    text = help_mod.build_help_text()
    _append(gui, text + '\n\n')


def execute_console_command(gui):
    """Выполнить команду в консоли (из gui.console_input)."""
    command = gui.console_input.get().strip()
    if not command:
        return

    gui.console_input.delete(0, tk.END)

    parts = command.split(maxsplit=1)
    cmd_name = parts[0].lower()
    cmd_arg = parts[1] if len(parts) > 1 else ''

    # UI-only команды.
    if cmd_name == 'очистить':
        _clear(gui)
        return

    # Помощь — из реестра.
    if cmd_name == 'помощь':
        _append(gui, f'> {command}\n')
        _run_help(gui)
        return

    # Тесты — фоново.
    if cmd_name == 'тесты':
        _append(gui, f'> {command}\n')
        _run_tests(gui, cmd_arg)
        return

    # git <подкоманда> — через git_jobs.
    if cmd_name == 'git':
        _append(gui, f'> {command}\n')
        _run_git(gui, cmd_arg)
        return

    # Остальное — как раньше, через агента.
    is_show = (cmd_name == 'покажи')
    clear_before_show = bool(
        gui.settings_data.get('console_clear_before_show', True)
    )

    if is_show and clear_before_show:
        _clear(gui)

    if not is_show or not clear_before_show:
        _append(gui, f'> {command}\n')

    try:
        result = gui.agent.execute(command)
        _append(gui, f'{result}\n\n')
    except Exception as e:
        _append(gui, f'ОШИБКА: {e}\n\n')

    if is_show:
        gui.console_output.mark_set(tk.INSERT, '1.0')
        gui.console_output.see('1.0')
        gui.console_output.yview_moveto(0)

    if not gui.agent.running:
        gui.on_closing()