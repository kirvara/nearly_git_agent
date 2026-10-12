# -*- coding: utf-8 -*-
"""Вкладка «Настройки» для NearlyGitAgent GUI.

Функция build_settings_tab(gui) создаёт содержимое вкладки.

Хранит:
- Подтверждать перед коммитом
- Архив: включение, интервал, отложить, поведение при закрытии, ротация
- Облако: копирование, папка, проверка (блок виден только при включённом облаке)
- Журнал: лимит записей
- Файлы: показ служебных, глубина разворачивания
- Уведомления: Статус-бар / Всплывающее окно
- Кнопка «Сбросить к умолчанию»

Прокрутка: Canvas + Scrollbar + Frame внутри. Панель скролла справа
повторяет стиль вкладки «Консоль» (кнопки ⬆/⬇ + ttk.Scrollbar).

Логика хранения — в core/settings.py, вкладка — только UI.

Использование из ui/gui.py:

    from ui.settings_tab import build_settings_tab
    self.tab_settings = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_settings, text='Настройки')
    build_settings_tab(self)
"""

import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from core import settings as app_settings


JOURNAL_ENTRIES_CHOICES = [20, 10, 5, 0]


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

    # ==================== Область прокрутки ====================
    # Контейнер: canvas слева + панель скролла справа.
    # Стиль панели скролла повторяет вкладку «Консоль» (кнопки ⬆/⬇ + ttk.Scrollbar).
    scroll_outer = tk.Frame(tab, bg='#ecf0f1')
    scroll_outer.pack(fill=tk.BOTH, expand=True)

    # Панель скролла (справа, ширина 32px) — как в «Консоли»
    scroll_frame = tk.Frame(scroll_outer, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    # Canvas (слева) — держит содержимое
    canvas = tk.Canvas(scroll_outer, bg='#ecf0f1', highlightthickness=0)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # outer — содержимое внутри canvas. Внутренние отступы — через padx/pady
    # самого фрейма, а не через pack.
    outer = tk.Frame(canvas, bg='#ecf0f1', padx=20, pady=20)
    canvas_window = canvas.create_window((0, 0), window=outer, anchor='nw')

    def _on_outer_configure(event):
        canvas.configure(scrollregion=canvas.bbox('all'))

    def _on_canvas_configure(event):
        canvas.itemconfigure(canvas_window, width=event.width)

    outer.bind('<Configure>', _on_outer_configure)
    canvas.bind('<Configure>', _on_canvas_configure)

    # Кнопка ⬆ (в начале)
    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: canvas.yview_moveto(0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        highlightthickness=0,
        takefocus=0,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    # Ползунок (по центру)
    scrollbar = ttk.Scrollbar(
        scroll_frame,
        orient=tk.VERTICAL,
        command=canvas.yview
    )
    scrollbar.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    canvas.config(yscrollcommand=scrollbar.set)

    # Кнопка ⬇ (в конце)
    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: canvas.yview_moveto(1.0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        highlightthickness=0,
        takefocus=0,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    # Колесо мыши — только когда курсор над вкладкой «Настройки».
    # Иначе перехватывает колесо на других вкладках (например, «Файлы»).
    def _on_mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), 'units')

    def _bind_mousewheel(event):
        canvas.bind_all('<MouseWheel>', _on_mousewheel)

    def _unbind_mousewheel(event):
        canvas.unbind_all('<MouseWheel>')

    canvas.bind('<Enter>', _bind_mousewheel)
    canvas.bind('<Leave>', _unbind_mousewheel)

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

    # --- Отложить (спинбокс) ---
    snooze_row = tk.Frame(archive_frame, bg='#ecf0f1')
    snooze_row.pack(anchor='w', pady=(4, 0))

    tk.Label(
        snooze_row,
        text='Отложить, мин:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    archive_snooze_var = tk.IntVar(
        value=int(gui.settings_data.get('archive_snooze_minutes', 15))
    )
    snooze_spin = tk.Spinbox(
        snooze_row,
        from_=5, to=120, increment=5,
        textvariable=archive_snooze_var,
        width=5,
        font=('Consolas', 10),
        validate='key',
        validatecommand=(gui.root.register(_make_int_validator(3)), '%P'),
        command=lambda: _on_spin_change(
            gui, 'archive_snooze_minutes', archive_snooze_var, 5, 120
        )
    )
    snooze_spin.pack(side=tk.LEFT, padx=(5, 5))
    snooze_spin.bind(
        '<Return>',
        lambda e: _on_spin_change(gui, 'archive_snooze_minutes', archive_snooze_var, 5, 120)
    )
    snooze_spin.bind(
        '<FocusOut>',
        lambda e: _on_spin_change(gui, 'archive_snooze_minutes', archive_snooze_var, 5, 120)
    )

    tk.Label(
        snooze_row,
        text='(5–120)',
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

    # --- Облако ---
    cloud_enabled_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('cloud_enabled', False))
    )
    tk.Checkbutton(
        archive_frame,
        text='Копировать в облако',
        variable=cloud_enabled_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_cloud_enabled_change(gui, cloud_enabled_var)
    ).pack(anchor='w', pady=(8, 0))

    # Блок облака: поле пути + кнопки + статус. Скрывается при выключенном облаке.
    cloud_block_frame = tk.Frame(archive_frame, bg='#ecf0f1')
    cloud_block_frame.pack(anchor='w', pady=(4, 0), fill=tk.X)

    cloud_row = tk.Frame(cloud_block_frame, bg='#ecf0f1')
    cloud_row.pack(anchor='w', fill=tk.X)

    tk.Label(
        cloud_row,
        text='Папка:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    cloud_dir_var = tk.StringVar(
        value=str(gui.settings_data.get('cloud_dir', ''))
    )
    cloud_entry = tk.Entry(
        cloud_row,
        textvariable=cloud_dir_var,
        font=('Consolas', 10),
        width=40,
    )
    cloud_entry.pack(side=tk.LEFT, padx=(5, 5), fill=tk.X, expand=True)

    tk.Button(
        cloud_row,
        text='Обзор…',
        command=lambda: _choose_cloud_dir(gui, cloud_dir_var),
        bg='#3498db', fg='white',
        font=('Segoe UI', 9), bd=0, padx=10,
        activebackground='#2980b9', activeforeground='white',
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=(0, 3))

    tk.Button(
        cloud_row,
        text='Проверить',
        command=lambda: _check_cloud_dir(gui, cloud_dir_var),
        bg='#3498db', fg='white',
        font=('Segoe UI', 9), bd=0, padx=10,
        activebackground='#2980b9', activeforeground='white',
        cursor='hand2',
    ).pack(side=tk.LEFT)

    # Строка статуса под полем папки
    cloud_status_var = tk.StringVar(value='')
    tk.Label(
        cloud_block_frame,
        textvariable=cloud_status_var,
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        anchor='w',
    ).pack(anchor='w', pady=(2, 0))

    # Сохранение пути при потере фокуса / Enter
    cloud_entry.bind(
        '<Return>',
        lambda e: _on_cloud_dir_change(gui, cloud_dir_var, cloud_status_var)
    )
    cloud_entry.bind(
        '<FocusOut>',
        lambda e: _on_cloud_dir_change(gui, cloud_dir_var, cloud_status_var)
    )

    # --- Журнал неудачных попыток ---
    journal_row = tk.Frame(archive_frame, bg='#ecf0f1')
    journal_row.pack(anchor='w', pady=(8, 0))

    tk.Label(
        journal_row,
        text='Журнал неудач, записей:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    journal_var = tk.StringVar(
        value=str(gui.settings_data.get('journal_max_entries', 20))
    )
    journal_combo = ttk.Combobox(
        journal_row,
        textvariable=journal_var,
        values=[str(v) for v in JOURNAL_ENTRIES_CHOICES],
        state='readonly',
        width=5,
        font=('Consolas', 10),
    )
    journal_combo.pack(side=tk.LEFT, padx=(5, 5))
    journal_combo.bind(
        '<<ComboboxSelected>>',
        lambda e: _on_journal_change(gui, journal_var)
    )

    tk.Label(
        journal_row,
        text='(0 — выключить)',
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
    gui.settings_archive_snooze_var = archive_snooze_var
    gui.settings_archive_on_close_var = archive_on_close_var
    gui.settings_archive_on_close_ask_var = archive_on_close_ask_var
    gui.settings_archive_prune_enabled_var = archive_prune_enabled_var
    gui.settings_archive_prune_keep_var = archive_prune_keep_var

    gui.settings_cloud_enabled_var = cloud_enabled_var
    gui.settings_cloud_dir_var = cloud_dir_var
    gui.settings_cloud_status_var = cloud_status_var
    gui.settings_cloud_block_frame = cloud_block_frame
    gui.settings_journal_var = journal_var

    gui.settings_files_show_hidden_var = files_show_hidden_var
    gui.settings_files_expand_level_var = files_expand_level_var

    gui.settings_statusbar_var = statusbar_var
    gui.settings_messagebox_var = messagebox_var

    # Первичная установка видимости блока облака
    _update_cloud_block_visibility(gui)


def _update_cloud_block_visibility(gui):
    """Показать/скрыть блок облака в зависимости от cloud_enabled."""
    if not hasattr(gui, 'settings_cloud_block_frame'):
        return
    enabled = bool(gui.settings_data.get('cloud_enabled', False))
    frame = gui.settings_cloud_block_frame
    if enabled:
        frame.pack(anchor='w', pady=(4, 0), fill=tk.X)
    else:
        frame.pack_forget()


def _on_change(gui, key, value):
    """Обработка изменения настройки-галочки — сохранить в файл."""
    gui.settings_data[key] = value
    app_settings.save_settings(gui.settings_data)


def _on_cloud_enabled_change(gui, enabled_var):
    """Обработка галочки «Копировать в облако» — сохранение + видимость блока."""
    value = bool(enabled_var.get())
    gui.settings_data['cloud_enabled'] = value
    app_settings.save_settings(gui.settings_data)
    _update_cloud_block_visibility(gui)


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


def _on_cloud_dir_change(gui, dir_var, status_var):
    """Сохранить cloud_dir при потере фокуса / Enter."""
    value = dir_var.get().strip()
    gui.settings_data['cloud_dir'] = value
    app_settings.save_settings(gui.settings_data)
    _update_cloud_status(gui, value, status_var)


def _on_journal_change(gui, journal_var):
    """Сохранить journal_max_entries при выборе из Combobox."""
    try:
        value = int(journal_var.get())
    except (tk.TclError, ValueError):
        value = 20
    if value not in JOURNAL_ENTRIES_CHOICES:
        value = 20
    gui.settings_data['journal_max_entries'] = value
    app_settings.save_settings(gui.settings_data)


def _choose_cloud_dir(gui, dir_var):
    """Выбрать папку облака через диалог."""
    current = dir_var.get().strip()
    initial = current if os.path.isdir(current) else os.path.expanduser('~')
    chosen = filedialog.askdirectory(
        title='Выберите папку облака',
        initialdir=initial,
        mustexist=False,
    )
    if chosen:
        dir_var.set(chosen)
        gui.settings_data['cloud_dir'] = chosen
        app_settings.save_settings(gui.settings_data)
        _update_cloud_status(gui, chosen, gui.settings_cloud_status_var)


def _check_cloud_dir(gui, dir_var):
    """Проверить папку облака. При отсутствии — предложить создать."""
    path = dir_var.get().strip()

    if not path:
        gui.settings_cloud_status_var.set('✗ Путь не задан')
        return

    if os.path.isdir(path):
        _update_cloud_status(gui, path, gui.settings_cloud_status_var)
        return

    # Папки нет — предложить создать
    create = messagebox.askyesno(
        'Папка не найдена',
        f'Папки не существует:\n{path}\n\nСоздать её?'
    )
    if not create:
        gui.settings_cloud_status_var.set('✗ Папка не найдена')
        return

    try:
        os.makedirs(path, exist_ok=True)
    except OSError as exc:
        messagebox.showerror(
            'Ошибка',
            f'Не удалось создать папку:\n{exc}'
        )
        gui.settings_cloud_status_var.set('✗ Не удалось создать')
        return

    gui.settings_data['cloud_dir'] = path
    app_settings.save_settings(gui.settings_data)
    _update_cloud_status(gui, path, gui.settings_cloud_status_var)


def _update_cloud_status(gui, path, status_var):
    """Обновить строку статуса папки облака."""
    if not path:
        status_var.set('')
        return
    if os.path.isdir(path):
        status_var.set('✓ Папка найдена')
    else:
        status_var.set('✗ Папка не найдена')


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
    if hasattr(gui, 'settings_archive_snooze_var'):
        gui.settings_archive_snooze_var.set(gui.settings_data['archive_snooze_minutes'])
    if hasattr(gui, 'settings_archive_on_close_var'):
        gui.settings_archive_on_close_var.set(gui.settings_data['archive_on_close'])
    if hasattr(gui, 'settings_archive_on_close_ask_var'):
        gui.settings_archive_on_close_ask_var.set(gui.settings_data['archive_on_close_ask'])
    if hasattr(gui, 'settings_archive_prune_enabled_var'):
        gui.settings_archive_prune_enabled_var.set(gui.settings_data['archive_prune_enabled'])
    if hasattr(gui, 'settings_archive_prune_keep_var'):
        gui.settings_archive_prune_keep_var.set(gui.settings_data['archive_prune_keep'])

    if hasattr(gui, 'settings_cloud_enabled_var'):
        gui.settings_cloud_enabled_var.set(gui.settings_data['cloud_enabled'])
    if hasattr(gui, 'settings_cloud_dir_var'):
        gui.settings_cloud_dir_var.set(gui.settings_data['cloud_dir'])
        _update_cloud_status(
            gui, gui.settings_data['cloud_dir'],
            gui.settings_cloud_status_var
        )
    if hasattr(gui, 'settings_journal_var'):
        gui.settings_journal_var.set(str(gui.settings_data['journal_max_entries']))

    if hasattr(gui, 'settings_files_show_hidden_var'):
        gui.settings_files_show_hidden_var.set(gui.settings_data['files_show_hidden'])
    if hasattr(gui, 'settings_files_expand_level_var'):
        gui.settings_files_expand_level_var.set(gui.settings_data['files_expand_level'])

    if hasattr(gui, 'settings_statusbar_var'):
        gui.settings_statusbar_var.set(gui.settings_data['notify_statusbar'])
    if hasattr(gui, 'settings_messagebox_var'):
        gui.settings_messagebox_var.set(gui.settings_data['notify_messagebox'])

    # Пересчитать видимость блока облака после сброса
    _update_cloud_block_visibility(gui)

    gui.status_bar.config(text='Настройки сброшены к умолчанию')