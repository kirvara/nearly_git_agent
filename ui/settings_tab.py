# -*- coding: utf-8 -*-
"""Вкладка «Настройки» для NearlyGitAgent GUI.

Функция build_settings_tab(gui) создаёт содержимое вкладки.

Хранит:
- Подтверждать перед коммитом
- Архив: включение, интервал, поведение при закрытии, ротация
- Файлы: показ служебных, глубина разворачивания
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


def _make_int_validator(max_digits):
    """Вернуть валидатор для Spinbox: только цифры, не больше max_digits знаков.

    Пустая строка разрешена — чтобы пользователь мог стереть и ввести заново.
    """
    def validate(new_value):
        if new_value == '':
            return True
        if not new_value.isdigit():
            return False
        if len(new_value) > max_digits:
            return False
        return True
    return validate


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

    # ==================== Раздел «Архив» ====================
    archive_frame = tk.LabelFrame(
        outer,
        text='Архив',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    archive_frame.pack(fill=tk.X, pady=(0, 15))

    # --- Авто-архивация (галочка) ---
    archive_enabled_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('archive_enabled', True))
    )
    tk.Checkbutton(
        archive_frame,
        text='Авто-архивация по таймеру',
        variable=archive_enabled_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'archive_enabled', archive_enabled_var.get())
    ).pack(anchor='w')

    # --- Интервал (спинбокс) ---
    interval_row = tk.Frame(archive_frame, bg='#ecf0f1')
    interval_row.pack(anchor='w', pady=(4, 0))

    tk.Label(
        interval_row,
        text='Интервал, мин:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    archive_interval_var = tk.IntVar(
        value=int(gui.settings_data.get('archive_interval_minutes', 60))
    )
    interval_spin = tk.Spinbox(
        interval_row,
        from_=15, to=120, increment=5,
        textvariable=archive_interval_var,
        width=5,
        font=('Consolas', 10),
        validate='key',
        validatecommand=(gui.root.register(_make_int_validator(3)), '%P'),
        command=lambda: _on_spin_change(
            gui, 'archive_interval_minutes', archive_interval_var, 15, 120
        )
    )
    interval_spin.pack(side=tk.LEFT, padx=(5, 5))
    interval_spin.bind(
        '<Return>',
        lambda e: _on_spin_change(gui, 'archive_interval_minutes', archive_interval_var, 15, 120)
    )
    interval_spin.bind(
        '<FocusOut>',
        lambda e: _on_spin_change(gui, 'archive_interval_minutes', archive_interval_var, 15, 120)
    )

    tk.Label(
        interval_row,
        text='(15–120)',
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        fg='#7f8c8d',
    ).pack(side=tk.LEFT)

    # --- При закрытии ---
    archive_on_close_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('archive_on_close', True))
    )
    tk.Checkbutton(
        archive_frame,
        text='Архивировать при закрытии',
        variable=archive_on_close_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'archive_on_close', archive_on_close_var.get())
    ).pack(anchor='w', pady=(8, 0))

    archive_on_close_ask_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('archive_on_close_ask', True))
    )
    tk.Checkbutton(
        archive_frame,
        text='    Спрашивать при закрытии',
        variable=archive_on_close_ask_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'archive_on_close_ask', archive_on_close_ask_var.get())
    ).pack(anchor='w')

    # --- Ротация ---
    archive_prune_enabled_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('archive_prune_enabled', False))
    )
    tk.Checkbutton(
        archive_frame,
        text='Удалять старые архивы',
        variable=archive_prune_enabled_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'archive_prune_enabled', archive_prune_enabled_var.get())
    ).pack(anchor='w', pady=(8, 0))

    keep_row = tk.Frame(archive_frame, bg='#ecf0f1')
    keep_row.pack(anchor='w', pady=(4, 0))

    tk.Label(
        keep_row,
        text='Хранить, шт:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    archive_prune_keep_var = tk.IntVar(
        value=int(gui.settings_data.get('archive_prune_keep', 20))
    )
    keep_spin = tk.Spinbox(
        keep_row,
        from_=1, to=1000, increment=1,
        textvariable=archive_prune_keep_var,
        width=5,
        font=('Consolas', 10),
        validate='key',
        validatecommand=(gui.root.register(_make_int_validator(4)), '%P'),
        command=lambda: _on_spin_change(
            gui, 'archive_prune_keep', archive_prune_keep_var, 1, 1000
        )
    )
    keep_spin.pack(side=tk.LEFT, padx=(5, 5))
    keep_spin.bind(
        '<Return>',
        lambda e: _on_spin_change(gui, 'archive_prune_keep', archive_prune_keep_var, 1, 1000)
    )
    keep_spin.bind(
        '<FocusOut>',
        lambda e: _on_spin_change(gui, 'archive_prune_keep', archive_prune_keep_var, 1, 1000)
    )

    tk.Label(
        keep_row,
        text='(1–1000)',
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        fg='#7f8c8d',
    ).pack(side=tk.LEFT)

    # ==================== Раздел «Файлы» ====================
    files_frame = tk.LabelFrame(
        outer,
        text='Файлы',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    files_frame.pack(fill=tk.X, pady=(0, 15))

    files_show_hidden_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('files_show_hidden', False))
    )
    tk.Checkbutton(
        files_frame,
        text='Показывать служебные папки',
        variable=files_show_hidden_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'files_show_hidden', files_show_hidden_var.get())
    ).pack(anchor='w')

    expand_row = tk.Frame(files_frame, bg='#ecf0f1')
    expand_row.pack(anchor='w', pady=(4, 0))

    tk.Label(
        expand_row,
        text='Разворачивать на, ур:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    files_expand_level_var = tk.IntVar(
        value=int(gui.settings_data.get('files_expand_level', 1))
    )
    expand_spin = tk.Spinbox(
        expand_row,
        from_=0, to=5, increment=1,
        textvariable=files_expand_level_var,
        width=5,
        font=('Consolas', 10),
        validate='key',
        validatecommand=(gui.root.register(_make_int_validator(1)), '%P'),
        command=lambda: _on_spin_change(
            gui, 'files_expand_level', files_expand_level_var, 0, 5
        )
    )
    expand_spin.pack(side=tk.LEFT, padx=(5, 5))
    expand_spin.bind(
        '<Return>',
        lambda e: _on_spin_change(gui, 'files_expand_level', files_expand_level_var, 0, 5)
    )
    expand_spin.bind(
        '<FocusOut>',
        lambda e: _on_spin_change(gui, 'files_expand_level', files_expand_level_var, 0, 5)
    )

    tk.Label(
        expand_row,
        text='(0–5)',
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        fg='#7f8c8d',
    ).pack(side=tk.LEFT)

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

    gui.settings_archive_enabled_var = archive_enabled_var
    gui.settings_archive_interval_var = archive_interval_var
    gui.settings_archive_on_close_var = archive_on_close_var
    gui.settings_archive_on_close_ask_var = archive_on_close_ask_var
    gui.settings_archive_prune_enabled_var = archive_prune_enabled_var
    gui.settings_archive_prune_keep_var = archive_prune_keep_var

    gui.settings_files_show_hidden_var = files_show_hidden_var
    gui.settings_files_expand_level_var = files_expand_level_var

    gui.settings_statusbar_var = statusbar_var
    gui.settings_messagebox_var = messagebox_var


def _on_change(gui, key, value):
    """Обработка изменения настройки-галочки — сохранить в файл."""
    gui.settings_data[key] = value
    app_settings.save_settings(gui.settings_data)


def _on_spin_change(gui, key, var, min_val, max_val):
    """Обработка изменения спинбокса.

    - Берёт значение из IntVar.
    - Мусор → откат к сохранённому значению.
    - Вне диапазона → обрезка до min_val / max_val.
    - Сохраняет в settings.json.
    """
    try:
        value = int(var.get())
    except (tk.TclError, ValueError):
        var.set(int(gui.settings_data.get(key, min_val)))
        return

    # Обрезать по диапазону
    if value < min_val:
        value = min_val
    elif value > max_val:
        value = max_val

    var.set(value)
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

    if hasattr(gui, 'settings_archive_enabled_var'):
        gui.settings_archive_enabled_var.set(gui.settings_data['archive_enabled'])
    if hasattr(gui, 'settings_archive_interval_var'):
        gui.settings_archive_interval_var.set(gui.settings_data['archive_interval_minutes'])
    if hasattr(gui, 'settings_archive_on_close_var'):
        gui.settings_archive_on_close_var.set(gui.settings_data['archive_on_close'])
    if hasattr(gui, 'settings_archive_on_close_ask_var'):
        gui.settings_archive_on_close_ask_var.set(gui.settings_data['archive_on_close_ask'])
    if hasattr(gui, 'settings_archive_prune_enabled_var'):
        gui.settings_archive_prune_enabled_var.set(gui.settings_data['archive_prune_enabled'])
    if hasattr(gui, 'settings_archive_prune_keep_var'):
        gui.settings_archive_prune_keep_var.set(gui.settings_data['archive_prune_keep'])

    if hasattr(gui, 'settings_files_show_hidden_var'):
        gui.settings_files_show_hidden_var.set(gui.settings_data['files_show_hidden'])
    if hasattr(gui, 'settings_files_expand_level_var'):
        gui.settings_files_expand_level_var.set(gui.settings_data['files_expand_level'])

    if hasattr(gui, 'settings_statusbar_var'):
        gui.settings_statusbar_var.set(gui.settings_data['notify_statusbar'])
    if hasattr(gui, 'settings_messagebox_var'):
        gui.settings_messagebox_var.set(gui.settings_data['notify_messagebox'])

    gui.status_bar.config(text='Настройки сброшены к умолчанию')