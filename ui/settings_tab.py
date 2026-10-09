# -*- coding: utf-8 -*-
"""Вкладка «Настройки» для NearlyGitAgent GUI.

Функция build_settings_tab(gui) создаёт содержимое вкладки.

Хранит:
- Подтверждать перед коммитом
- Уведомления: Статус-бар / Всплывающее окно
- Кнопка «Сбросить к умолчанию»

Логика хранения — в core/settings.py, вкладка — только UI.

Использование из ui/gui.py:

    from ui.settings_tab import build_settings_tab
    self.tab_settings = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_settings, text='Настройки')
    build_settings_tab(self)
"""

import tkinter as tk
from tkinter import ttk, messagebox

from core import settings as app_settings


def build_settings_tab(gui):
    """Построить вкладку «Настройки» внутри gui.tab_settings."""
    tab = gui.tab_settings

    # Основной контейнер
    outer = tk.Frame(tab, bg='#ecf0f1')
    outer.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

    # ==================== Раздел «Коммит» ====================
    commit_frame = tk.LabelFrame(
        outer,
        text='Коммит',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    commit_frame.pack(fill=tk.X, pady=(0, 15))

    confirm_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('confirm_before_commit', False))
    )
    confirm_check = tk.Checkbutton(
        commit_frame,
        text='Подтверждать перед коммитом',
        variable=confirm_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'confirm_before_commit', confirm_var.get())
    )
    confirm_check.pack(anchor='w')

    # ==================== Раздел «Уведомления» ====================
    notify_frame = tk.LabelFrame(
        outer,
        text='Уведомления',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    notify_frame.pack(fill=tk.X, pady=(0, 15))

    statusbar_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('notify_statusbar', True))
    )
    statusbar_check = tk.Checkbutton(
        notify_frame,
        text='Статус-бар',
        variable=statusbar_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'notify_statusbar', statusbar_var.get())
    )
    statusbar_check.pack(anchor='w')

    messagebox_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('notify_messagebox', True))
    )
    messagebox_check = tk.Checkbutton(
        notify_frame,
        text='Всплывающее окно',
        variable=messagebox_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'notify_messagebox', messagebox_var.get())
    )
    messagebox_check.pack(anchor='w')

    # ==================== Раздел «Сброс» ====================
    reset_frame = tk.LabelFrame(
        outer,
        text='Сброс',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    reset_frame.pack(fill=tk.X)

    tk.Button(
        reset_frame,
        text='Сбросить к умолчанию',
        command=lambda: _reset_to_defaults(gui),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        activebackground='#7f8c8d',
        activeforeground='white',
        cursor='hand2'
    ).pack(anchor='w')

    # Сохраняем ссылки в gui для возможного обновления извне
    gui.settings_confirm_var = confirm_var
    gui.settings_statusbar_var = statusbar_var
    gui.settings_messagebox_var = messagebox_var


def _on_change(gui, key, value):
    """Обработка изменения настройки — сохранить в файл."""
    gui.settings_data[key] = value
    app_settings.save_settings(gui.settings_data)


def _reset_to_defaults(gui):
    """Сбросить все настройки к значениям по умолчанию."""
    if not messagebox.askyesno(
        'Подтверждение',
        'Сбросить все настройки к значениям по умолчанию?'
    ):
        return

    gui.settings_data = dict(app_settings.DEFAULT_SETTINGS)
    app_settings.save_settings(gui.settings_data)

    # Обновить UI
    if hasattr(gui, 'settings_confirm_var'):
        gui.settings_confirm_var.set(gui.settings_data['confirm_before_commit'])
    if hasattr(gui, 'settings_statusbar_var'):
        gui.settings_statusbar_var.set(gui.settings_data['notify_statusbar'])
    if hasattr(gui, 'settings_messagebox_var'):
        gui.settings_messagebox_var.set(gui.settings_data['notify_messagebox'])

    gui.status_bar.config(text='Настройки сброшены к умолчанию')