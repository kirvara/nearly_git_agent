# -*- coding: utf-8 -*-
"""Вкладка «Git» для NearlyGitAgent GUI.

Использование из ui/gui.py:

    from ui.git_tab import build_git_tab
    ...
    self.tab_git = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_git, text='Git')
    build_git_tab(self)

Логика git — в core/git_ops.py. Кнопки вкладки вызывают те же
функции, что и консольные команды агента (через agent.execute).
"""

import tkinter as tk
from tkinter import ttk

from ui.spinner import start_spinner, stop_spinner
from ui.text_helpers import attach_context_menu, attach_copy_select_bindings


def build_git_tab(gui):
    """Построить вкладку «Git» внутри gui.tab_git."""
    tab = gui.tab_git

    # ==================== Панель управления ====================
    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    tk.Button(
        ctrl_frame,
        text='Статус',
        command=lambda: _run_git_op(gui, 'git-статус'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=(10, 5))

    tk.Button(
        ctrl_frame,
        text='Лог',
        command=lambda: _run_git_op(gui, 'git-лог', _log_n(gui)),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        ctrl_frame,
        text='Диф',
        command=lambda: _run_git_op(gui, 'git-диф'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

    # Combobox N для лога
    tk.Label(
        ctrl_frame,
        text='Лог:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(15, 5))

    log_n_var = tk.StringVar(value='10')
    log_n_combo = ttk.Combobox(
        ctrl_frame,
        textvariable=log_n_var,
        state='readonly',
        width=4,
        font=('Consolas', 10),
        values=('5', '10', '20', '50')
    )
    log_n_combo.pack(side=tk.LEFT)

    # Статус со спиннером (справа)
    status = tk.Label(
        ctrl_frame,
        text='Готов',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='w',
        width=18
    )
    status.pack(side=tk.RIGHT, padx=15)

    # ==================== Панель коммита ====================
    commit_frame = tk.Frame(tab, bg='#34495e', height=50)
    commit_frame.pack(fill=tk.X, padx=0, pady=(1, 0))
    commit_frame.pack_propagate(False)

    tk.Label(
        commit_frame,
        text='Сообщение:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(10, 5))

    commit_input = tk.Entry(
        commit_frame,
        font=('Consolas', 10),
        bg='#ecf0f1',
        fg='#2c3e50'
    )
    commit_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=10)

    commit_btn = tk.Button(
        commit_frame,
        text='Создать коммит',
        command=lambda: _stub_commit(gui),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#7f8c8d',
        activeforeground='white',
        cursor='hand2',
        state=tk.DISABLED
    )
    commit_btn.pack(side=tk.RIGHT, padx=10)

    # ==================== Область вывода ====================
    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    main_frame = tk.Frame(output_container, bg='#2c3e50')
    main_frame.pack(fill=tk.BOTH, expand=True)

    output = tk.Text(
        main_frame,
        font=('Consolas', 10),
        wrap=tk.WORD,
        bg='#2c3e50',
        fg='#ecf0f1',
        insertbackground='white',
        padx=8,
        pady=8,
        bd=0,
        highlightthickness=0
    )
    output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: output.yview_moveto(0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    sb = ttk.Scrollbar(scroll_frame, orient=tk.VERTICAL, command=output.yview)
    sb.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    output.config(yscrollcommand=sb.set)

    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: output.yview_moveto(1.0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    # Теги
    output.tag_config('ok', foreground='#2ecc71')
    output.tag_config('fail', foreground='#e74c3c')
    output.tag_config('info', foreground='#3498db')
    output.tag_config('dim', foreground='#95a5a6')

    output.insert(tk.END, 'Вкладка «Git»\n', 'info')
    output.insert(tk.END, '=' * 50 + '\n', 'dim')
    output.insert(tk.END, 'Кнопки: Статус / Лог / Диф.\n', 'dim')
    output.insert(tk.END, '«Создать коммит» — второй шаг.\n\n', 'dim')
    output.config(state=tk.DISABLED)

    # Сохраняем ссылки на виджеты в gui
    gui.git_output = output
    gui.git_status = status
    gui.git_log_n_var = log_n_var
    gui.git_commit_input = commit_input
    gui.git_commit_btn = commit_btn

    # Контекстное меню и горячие клавиши
    attach_context_menu(
        output,
        gui.root,
        clear_callback=lambda: _clear_git_output(gui)
    )
    attach_copy_select_bindings(output, gui.root)


def _log_n(gui):
    """Вернуть выбранное N для лога как строку-аргумент."""
    try:
        n = gui.git_log_n_var.get()
    except AttributeError:
        return ''
    return n if n else ''


def _clear_git_output(gui):
    """Очистить вывод git-вкладки."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.delete('1.0', tk.END)
    out.config(state=tk.DISABLED)


def _run_git_op(gui, command, argument=''):
    """Выполнить git-команду через agent.execute в отдельном потоке."""
    import threading

    start_spinner(gui.git_status, 'Выполняется', color='#f39c12')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'> {command} {argument}\n'.rstrip() + '\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        full_cmd = command + (' ' + argument if argument else '')
        try:
            result = gui.agent.execute(full_cmd)
        except Exception as e:
            result = f'ОШИБКА: {e}'
        gui.root.after(0, _show_git_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def _show_git_result(gui, result):
    """Показать результат git-команды в главном потоке."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, result + '\n')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    # Простейшая оценка: ошибка или нет
    is_error = result.startswith('Ошибка') or result.startswith('ОШИБКА')
    if is_error:
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    else:
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')


def _stub_commit(gui):
    """Заглушка кнопки «Создать коммит» — второй шаг."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, '\n[коммит будет реализован на втором шаге]\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)