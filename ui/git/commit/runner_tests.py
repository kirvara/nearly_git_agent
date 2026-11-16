# -*- coding: utf-8 -*-
"""Прогон тестов перед коммитом (в фоне)."""

import os
import subprocess
import threading
import tkinter as tk

from ui.git.git_output import clear_git_output
from ui.spinner import start_spinner, stop_spinner


def run_tests_for_commit(gui, cc_message):
    """Прогнать тесты перед коммитом (в фоне)."""
    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Тесты...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Тесты', color='#f39c12')

    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Прогон тестов перед коммитом...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('тесты'):
            project_root = gui.agent.cwd or ''
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'
            try:
                proc = subprocess.run(
                    ['python', os.path.join('tests', 'run_tests.py')],
                    cwd=project_root,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=600,
                    env=env,
                )
                output = (proc.stdout or '') + (proc.stderr or '')
                returncode = proc.returncode
            except subprocess.TimeoutExpired:
                output = 'ТАЙМАУТ: тесты выполняются дольше 10 минут.\n'
                returncode = -1
            except Exception as e:
                output = f'ОШИБКА запуска тестов: {e}\n'
                returncode = -1

        gui.root.after(0, on_tests_for_commit_done, gui, cc_message, output, returncode)

    threading.Thread(target=worker, daemon=True).start()


def on_tests_for_commit_done(gui, cc_message, output, returncode):
    """Обработка результата тестов перед коммитом."""
    try:
        gui.notebook.select(gui.tab_git)
    except Exception:
        pass

    if returncode != 0:
        out = gui.git_output
        out.config(state=tk.NORMAL)
        out.insert(tk.END, output)
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.insert(tk.END, 'ТЕСТЫ УПАЛИ. Коммит отменён.\n', 'fail')
        out.insert(tk.END, 'Разберитесь с тестами и попробуйте снова.\n', 'fail')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)
        
        stop_spinner(gui.git_status, text='Тесты упали', color='#e74c3c')
        gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
        gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
        gui.status_bar.config(text='Тесты упали. Коммит отменён.')
        return

    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Тесты прошли успешно.\n', 'ok')
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Тесты OK', color='#2ecc71')
    gui.git_commit_btn.config(text='Создать')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')

    # Вызываем следующий шаг (он будет в flow.py)
    from ui.git.commit.flow import continue_commit
    continue_commit(gui, cc_message)