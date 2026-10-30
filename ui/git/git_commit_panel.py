# -*- coding: utf-8 -*-
"""Панель коммита вкладки «Git».

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).

Что здесь:
- build_commit_panel(gui) — собрать панель Тип / Область / Заголовок /
  Тело + счётчики + «✨ Сгенерировать» / «Создать» + чекбоксы
  тестов и проверки git-статуса.

Закрепляет на gui:
- gui.git_commit_type_var, gui.git_commit_scope_var,
  gui.git_commit_subject_var, gui.git_commit_body_text;
- gui.git_commit_subject_counter, gui.git_commit_body_counter;
- gui.git_commit_btn, gui.git_generate_btn;
- gui.git_tests_before_commit_var, gui.git_git_status_check_var.

Зависимости:
- do_commit, generate_commit — из ui.git.git_commit;
- get_areas — из core.commit_areas;
- attach_layout_indicator — из ui.layout;
- attach_context_menu, attach_copy_select_bindings — из ui.text_helpers (tk.Text);
- attach_entry_context_menu, attach_entry_copy_bindings — из ui.text_helpers (tk.Entry).

Контекстное меню и Ctrl+V привязаны к полям Заголовок (tk.Entry)
и Тело (tk.Text). Область (ttk.Combobox) — отдельный шаг, там API другой.
"""

import tkinter as tk
from tkinter import ttk

from core.commit_areas import get_areas
from ui.layout import attach_layout_indicator
from ui.git.git_commit import do_commit, generate_commit
from ui.text_helpers import (
    attach_context_menu, attach_copy_select_bindings,
    attach_entry_context_menu, attach_entry_copy_bindings,
    attach_combobox_context_menu,
)

def build_commit_panel(gui):
    """Собрать панель коммита внутри gui.tab_git."""
    tab = gui.tab_git

    commit_outer = tk.Frame(tab, bg='#34495e')
    commit_outer.pack(fill=tk.X, padx=0, pady=(1, 0))

    # ---- row1: Тип / Область / Заголовок / счётчик ----
    row1 = tk.Frame(commit_outer, bg='#34495e')
    row1.pack(fill=tk.X, padx=10, pady=(8, 2))

    tk.Label(
        row1, text='Тип:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_type_var = tk.StringVar(value='feat')
    commit_type_combo = ttk.Combobox(
        row1,
        textvariable=commit_type_var,
        state='readonly',
        width=8,
        font=('Consolas', 10),
        values=(
            'feat', 'fix', 'docs', 'chore', 'refactor', 'test',
            'style', 'perf', 'build', 'ci', 'revert'
        )
    )
    commit_type_combo.pack(side=tk.LEFT, padx=(5, 15))

    tk.Label(
        row1, text='Область:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_scope_var = tk.StringVar(value='')
    commit_scope_combo = ttk.Combobox(
        row1,
        textvariable=commit_scope_var,
        state='normal',
        width=12,
        font=('Consolas', 10),
        values=tuple(get_areas(gui.settings_data)),
    )
    commit_scope_combo.pack(side=tk.LEFT, padx=(5, 15))

    attach_combobox_context_menu(commit_scope_combo, gui.root)

    tk.Label(
        row1, text='Заголовок:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_subject_var = tk.StringVar(value='')
    commit_subject_entry = tk.Entry(
        row1,
        textvariable=commit_subject_var,
        font=('Consolas', 10),
        bg='#ecf0f1', fg='#2c3e50'
    )
    commit_subject_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))

    attach_entry_context_menu(commit_subject_entry, gui.root)
    attach_entry_copy_bindings(commit_subject_entry, gui.root)

    commit_subject_counter = tk.Label(
        row1,
        text='0/50',
        font=('Consolas', 9),
        bg='#34495e',
        fg='#95a5a6',
        width=8,
        anchor='w'
    )
    commit_subject_counter.pack(side=tk.LEFT)

    # ---- row2: Тело / счётчик / кнопки ----
    row2 = tk.Frame(commit_outer, bg='#34495e')
    row2.pack(fill=tk.X, padx=10, pady=(2, 8))

    attach_layout_indicator(row2, gui, bg='#34495e')

    tk.Label(
        row2, text='Тело:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT, anchor='n')

    commit_body_text = tk.Text(
        row2,
        font=('Consolas', 10),
        bg='#ecf0f1', fg='#2c3e50',
        height=3,
        wrap=tk.NONE,
        bd=0,
        highlightthickness=0,
        padx=4,
        pady=4
    )
    commit_body_text.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))

    attach_context_menu(commit_body_text, gui.root)
    attach_copy_select_bindings(commit_body_text, gui.root)

    commit_body_counter = tk.Label(
        row2,
        text='строка: 0/72',
        font=('Consolas', 9),
        bg='#34495e',
        fg='#95a5a6',
        width=14,
        anchor='w'
    )
    commit_body_counter.pack(side=tk.LEFT)

    generate_btn = tk.Button(
        row2,
        text='✨ Сгенерировать',
        command=lambda: generate_commit(gui),
        bg='#9b59b6',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#8e44ad',
        activeforeground='white',
        cursor='hand2'
    )
    generate_btn.pack(side=tk.RIGHT, padx=(10, 5), anchor='s')

    commit_btn = tk.Button(
        row2,
        text='Создать',
        command=lambda: do_commit(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white',
        cursor='hand2'
    )
    commit_btn.pack(side=tk.RIGHT, padx=(10, 0), anchor='s')

    # ---- row3: чекбоксы «Проверять git-статус» и «Прогонять тесты» ----
    row3 = tk.Frame(commit_outer, bg='#34495e')
    row3.pack(fill=tk.X, padx=10, pady=(0, 8))

    git_status_check_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('git_status_check', True))
    )
    tk.Checkbutton(
        row3,
        text='Проверять git-статус перед коммитом',
        variable=git_status_check_var,
        bg='#34495e',
        fg='white',
        selectcolor='#34495e',
        activebackground='#34495e',
        activeforeground='white',
        font=('Segoe UI', 10),
        anchor='w',
        cursor='hand2',
        command=lambda: _on_git_status_check_change(gui, git_status_check_var)
    ).pack(side=tk.LEFT, padx=(0, 15))

    tests_before_commit_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('tests_before_commit', False))
    )
    tk.Checkbutton(
        row3,
        text='Прогонять тесты перед коммитом',
        variable=tests_before_commit_var,
        bg='#34495e',
        fg='white',
        selectcolor='#34495e',
        activebackground='#34495e',
        activeforeground='white',
        font=('Segoe UI', 10),
        anchor='w',
        cursor='hand2',
        command=lambda: _on_tests_before_commit_change(gui, tests_before_commit_var)
    ).pack(side=tk.LEFT)

    # ---- счётчики ----
    def _update_subject_counter(*args):
        n = len(commit_subject_var.get())
        commit_subject_counter.config(text=f'{n}/50')
        if n > 50:
            commit_subject_counter.config(fg='#e74c3c')
        else:
            commit_subject_counter.config(fg='#95a5a6')

    commit_subject_var.trace_add('write', _update_subject_counter)

    def _update_body_counter(event=None):
        try:
            idx = commit_body_text.index(tk.INSERT)
            line = idx.split('.')[0]
            line_text = commit_body_text.get(f'{line}.0', f'{line}.end')
            n = len(line_text)
        except Exception:
            n = 0
        commit_body_counter.config(text=f'строка: {n}/72')
        if n > 72:
            commit_body_counter.config(fg='#e74c3c')
        else:
            commit_body_counter.config(fg='#95a5a6')

    commit_body_text.bind('<KeyRelease>', _update_body_counter)
    commit_body_text.bind('<ButtonRelease-1>', _update_body_counter)

    # ---- закрепление на gui ----
    gui.git_commit_type_var = commit_type_var
    gui.git_commit_scope_var = commit_scope_var
    gui.git_commit_scope_combo = commit_scope_combo
    gui.git_commit_subject_var = commit_subject_var
    gui.git_commit_body_text = commit_body_text
    gui.git_commit_subject_counter = commit_subject_counter
    gui.git_commit_body_counter = commit_body_counter
    gui.git_commit_btn = commit_btn
    gui.git_generate_btn = generate_btn
    gui.git_tests_before_commit_var = tests_before_commit_var
    gui.git_git_status_check_var = git_status_check_var


def _on_tests_before_commit_change(gui, var):
    """Сохранить настройку «Прогонять тесты перед коммитом»."""
    from core import settings as app_settings
    gui.settings_data['tests_before_commit'] = bool(var.get())
    app_settings.save_settings(gui.settings_data)


def _on_git_status_check_change(gui, var):
    """Сохранить настройку «Проверять git-статус перед коммитом»."""
    from core import settings as app_settings
    gui.settings_data['git_status_check'] = bool(var.get())
    app_settings.save_settings(gui.settings_data)