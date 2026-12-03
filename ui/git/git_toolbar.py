"""Тулбар вкладки «Git»: Статус / Лог / Диф / Граф + N лога + ветка + статус.

Кнопки «Архив» и «Полный архив» перенесены в главное меню.
"""

import tkinter as tk
from tkinter import ttk

from core import git_ops
from ui.git.git_branch_indicator import refresh_branch_label
from ui.git.git_branches import ask_branch_name, ask_branch_switch
from ui.git.git_ops_actions import log_n, run_git_op
from ui.git.git_output import show_git_result


def _show_graph(gui):
    """Кнопка «Граф»: ASCII-граф коммитов всех веток.

    Read-only: структура строится через get_commit_graph,
    рендер — чистая render_graph_ascii (без git). Вывод — в
    область вывода вкладки, как у остальных операций.
    """
    graph = git_ops.get_commit_graph(
        cwd=getattr(gui, 'project_root', None)
    )
    if not graph['commits']:
        show_git_result(
            gui,
            'Граф пуст: коммитов нет '
            '(репозиторий пуст или недоступен).',
        )
        return

    branches = graph.get('branches') or []
    current = graph.get('current')
    header = 'Ветки: ' + (', '.join(branches) or '(нет)')
    if current:
        header = f'Текущая ветка: {current}. ' + header
    show_git_result(
        gui,
        header + '\n\n' + git_ops.render_graph_ascii(graph),
    )


def build_toolbar(gui):
    """Собрать панель управления вкладки «Git»."""
    tab = gui.tab_git

    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    tk.Button(
        ctrl_frame,
        text='Статус',
        command=lambda: run_git_op(gui, 'git-статус'),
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
        command=lambda: run_git_op(gui, 'git-лог', log_n(gui)),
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
        command=lambda: run_git_op(gui, 'git-диф'),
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
        text='Граф',
        command=lambda: _show_graph(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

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
        values=('5', '10', '20', '50', '100'),
        state='readonly',
        width=5,
        font=('Consolas', 10),
    )
    log_n_combo.pack(side=tk.LEFT)

    status = tk.Label(
        ctrl_frame,
        text='Готов',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='e'
    )
    status.pack(side=tk.RIGHT, padx=15)

    # Лейбл ветки пакуем ПОСЛЕ status: при side=RIGHT первый упакованный
    # оказывается правее, поэтому ветка встанет левее статуса.
    branch_label = tk.Label(
        ctrl_frame,
        text='Ветка: —',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='e'
    )
    branch_label.pack(side=tk.RIGHT, padx=(0, 40))

    gui.git_log_n_var = log_n_var
    gui.git_status = status
    gui.git_branch_label = branch_label

    branch_menu = tk.Menu(ctrl_frame, tearoff=0)
    branch_menu.add_command(
        label='Создать ветку…',
        command=lambda: ask_branch_name(gui),
    )
    branch_menu.add_command(
        label='Переключиться…',
        command=lambda: ask_branch_switch(gui),
    )
    branch_label.bind(
        '<Button-3>',
        lambda e: branch_menu.tk_popup(e.x_root, e.y_root),
    )
    branch_label.bind('<Double-Button-1>', lambda e: ask_branch_name(gui))

    refresh_branch_label(gui)
