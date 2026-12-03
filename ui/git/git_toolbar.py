"""Тулбар вкладки «Git»: Статус / Лог / Диф / Граф + N лога + ветка.

Кнопки «Архив» и «Полный архив» перенесены в главное меню.

Кнопка «Граф» переключает вкладку между областью вывода и деревом
графа веток (GitGraphTree): ветки верхним уровнем, коммиты по
требованию, панель просмотра коммита справа. Правка сообщения —
только для коммита HEAD (amend), у остальных — «коммит ушёл
в историю». «Статус», «Лог» и «Диф» возвращают область вывода.
"""

import tkinter as tk
from tkinter import ttk

from core import git_ops
from ui.git.git_branch_indicator import refresh_branch_label
from ui.git.git_branches import ask_branch_name, ask_branch_switch
from ui.git.git_graph_tree import GitGraphTree
from ui.git.git_ops_actions import log_n, run_git_op
from ui.spinner import stop_spinner


def _ensure_graph_tree(gui):
    """Лениво создать дерево графа (один раз за сессию)."""
    if getattr(gui, 'git_graph_tree', None) is None:
        gui.git_graph_tree = GitGraphTree(
            gui.tab_git,
            getattr(gui, 'project_root', None),
            on_edit_message=lambda info: _edit_commit_message(gui, info),
        )


def _show_graph(gui):
    """Показать дерево графа вместо области вывода."""
    _ensure_graph_tree(gui)
    if getattr(gui, '_graph_visible', False):
        return
    gui.git_output_container.pack_forget()
    gui.git_graph_tree.widget.pack(
        fill=tk.BOTH, expand=True, padx=10, pady=(5, 10),
    )
    gui._graph_visible = True
    gui.git_graph_btn.config(text='Вывод')
    # Верхний уровень (ветки) перечитываем при каждом показе:
    # за время с последнего показа могли смениться ветки или HEAD.
    gui.git_graph_tree.refresh()



def _show_output(gui):
    """Вернуть область вывода (скрыть дерево графа)."""
    if not getattr(gui, '_graph_visible', False):
        return
    gui.git_graph_tree.widget.pack_forget()
    gui.git_output_container.pack(
        fill=tk.BOTH, expand=True, padx=10, pady=(5, 10),
    )
    gui._graph_visible = False
    gui.git_graph_btn.config(text='Граф')


def _toggle_graph(gui):
    """Кнопка «Граф»/«Вывод»: переключение видов вкладки."""
    if getattr(gui, '_graph_visible', False):
        _show_output(gui)
    else:
        _show_graph(gui)


def _ask_commit_message(parent, message):
    """Модальный диалог правки сообщения коммита. None — отмена."""
    dlg = tk.Toplevel(parent)
    dlg.title('Изменить сообщение коммита')
    dlg.transient(parent)
    dlg.resizable(True, True)

    text = tk.Text(
        dlg, width=72, height=14,
        font=('Consolas', 10), wrap=tk.WORD,
    )
    text.insert('1.0', message)
    text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    result = {'msg': None}

    def on_ok():
        result['msg'] = text.get('1.0', tk.END).strip('\n')
        dlg.destroy()

    def on_cancel():
        dlg.destroy()

    btns = tk.Frame(dlg, bg='#ecf0f1')
    btns.pack(fill=tk.X, padx=10, pady=(0, 10))
    tk.Button(
        btns, text='OK', command=on_ok,
        bg='#3498db', fg='white', font=('Segoe UI', 10, 'bold'),
        padx=12, bd=0, cursor='hand2',
    ).pack(side=tk.RIGHT, padx=(5, 0))
    tk.Button(
        btns, text='Отмена', command=on_cancel,
        bg='#95a5a6', fg='white', font=('Segoe UI', 10),
        padx=12, bd=0, cursor='hand2',
    ).pack(side=tk.RIGHT)

    dlg.grab_set()
    text.focus_set()
    parent.wait_window(dlg)
    return result['msg']


def _edit_commit_message(gui, info):
    """Правка сообщения коммита HEAD через amend.

    Вызывается из GitGraphTree (кнопка на панели просмотра).
    После amend хэш коммита меняется — дерево перестраивается.
    """
    old = info['subject']
    if info.get('body'):
        old = old + '\n\n' + info['body']

    new = _ask_commit_message(gui.root, old)
    if new is None:
        return
    if new == old:
        gui.git_graph_tree.show_notice('Сообщение не изменилось.')
        return

    res = git_ops.run_git_args(
        ['commit', '--amend', '-m', new],
        cwd=getattr(gui, 'project_root', None),
    )
    if res.get('success'):
        stop_spinner(
            gui.git_status, text='Сообщение изменено', color='#2ecc71',
        )
        gui.git_graph_tree.refresh()
    else:
        stop_spinner(gui.git_status, text='Ошибка amend', color='#e74c3c')
        gui.git_graph_tree.show_notice(
            'ОШИБКА: ' + (res.get('stderr') or '').strip()
        )


def _graph_button(gui, frame):
    """Создать кнопку «Граф»/«Вывод» и закрепить на gui."""
    btn = tk.Button(
        frame,
        text='Граф',
        command=lambda: _toggle_graph(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    )
    btn.pack(side=tk.LEFT, padx=5)
    gui.git_graph_btn = btn
    return btn


def build_toolbar(gui):
    """Собрать панель управления вкладки «Git»."""
    tab = gui.tab_git

    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    tk.Button(
        ctrl_frame,
        text='Статус',
        command=lambda: (_show_output(gui), run_git_op(gui, 'git-статус')),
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
        command=lambda: (
            _show_output(gui), run_git_op(gui, 'git-лог', log_n(gui)),
        ),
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
        command=lambda: (_show_output(gui), run_git_op(gui, 'git-диф')),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

    _graph_button(gui, ctrl_frame)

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