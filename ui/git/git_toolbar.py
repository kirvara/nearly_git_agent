# -*- coding: utf-8 -*-
"""Тулбар вкладки «Git»: Статус / Лог / Диф / Архив / Полный архив + N лога + статус.

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).
Добавлена кнопка «📦 Полный архив» (2026-10-17).

Что здесь:
- build_toolbar(gui) — собрать панель управления, закрепить на gui:
  gui.git_log_n_var, gui.git_status, gui.git_archive_btn,
  gui.git_full_archive_btn.

Кнопки Статус/Лог/Диф вызывают run_git_op из git_ops_actions.
Кнопка «Архив» вызывает run_archive из git_archive.
Кнопка «📦 Полный архив» вызывает run_full_archive из git_archive.
"""

import tkinter as tk
from tkinter import ttk

from ui.git.git_ops_actions import run_git_op, log_n


def build_toolbar(gui):
    """Собрать панель управления вкладки «Git».

    Закрепляет на gui:
    - gui.git_log_n_var — StringVar для Combobox N;
    - gui.git_status — Label статуса (спиннер);
    - gui.git_archive_btn — кнопка «Архив» (delta);
    - gui.git_full_archive_btn — кнопка «📦 Полный архив».
    """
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

    archive_btn = tk.Button(
        ctrl_frame,
        text='Архив',
        command=lambda: _on_archive_clicked(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white',
        cursor='hand2'
    )
    archive_btn.pack(side=tk.LEFT, padx=(15, 5))

    full_archive_btn = tk.Button(
        ctrl_frame,
        text='📦 Полный архив',
        command=lambda: _on_full_archive_clicked(gui),
        bg='#16a085',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#138d75',
        activeforeground='white',
        cursor='hand2'
    )
    full_archive_btn.pack(side=tk.LEFT, padx=(5, 5))

    status = tk.Label(
        ctrl_frame,
        text='Готов',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='e'
    )
    status.pack(side=tk.RIGHT, padx=15)

    gui.git_log_n_var = log_n_var
    gui.git_status = status
    gui.git_archive_btn = archive_btn
    gui.git_full_archive_btn = full_archive_btn


def _on_archive_clicked(gui):
    """Обработчик кнопки «Архив» (delta)."""
    from ui.git.git_archive import run_archive
    run_archive(gui)


def _on_full_archive_clicked(gui):
    """Обработчик кнопки «📦 Полный архив»."""
    from ui.git.git_archive import run_full_archive
    run_full_archive(gui)