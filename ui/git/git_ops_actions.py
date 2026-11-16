# -*- coding: utf-8 -*-
"""Git-операции вкладки «Git»: Статус / Лог / Диф.

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).

Что здесь:
- log_n(gui) — N для команды git-лог (раньше — _log_n);
- run_git_op(gui, command, argument='') — запустить git-команду в фоне
  (раньше — _run_git_op).

Зависимости:
- clear_git_output, show_git_result — из ui.git.git_output;
- start_spinner — из ui.spinner.

Что НЕ здесь: архивация (git_archive), коммит (git_commit).
"""

import threading
import tkinter as tk

from ui.git.git_output import clear_git_output, show_git_result
from ui.spinner import start_spinner


def log_n(gui):
    """Получить N для команды git-лог."""
    try:
        return int(gui.git_log_n_var.get())
    except (ValueError, AttributeError):
        return 10


def run_git_op(gui, command, argument=''):
    """Запустить git-команду в фоне (раньше — _run_git_op)."""
    gui.git_commit_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Выполняется', color='#f39c12')

    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'> {command} {argument}\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('git'):
            try:
                result = gui.agent.execute(f'{command} {argument}'.strip())
            except Exception as e:
                result = f'ОШИБКА: {e}'
        gui.root.after(0, show_git_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()