# -*- coding: utf-8 -*-
"""Вкладка «Настройки» для NearlyGitAgent GUI.

Функция build_settings_tab(gui) создаёт содержимое вкладки.

Хранит:
- Коммит: подтверждение, режим проверки синтаксиса (full/dynamic)
- Архив: включение, интервал, отложить, поведение при закрытии, ротация
- Облако: копирование, папка, проверка (блок виден только при включённом облаке)
- Журнал: лимит записей
- Файлы: показ служебных, глубина разворачивания
- Редактор: только чтение, очистка консоли перед листингом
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


def _make_spinbox(parent, gui, label_text, key, min_val, max_val, default,
                  increment=1, gui_attr=None):
    """Создать строку настройки: Label + Spinbox + подсказка диапазона.

    parent    — контейнер (Frame), куда упакуется строка.
    gui       — главное окно (нужно для settings_data и root.register).
    key       — ключ в settings.json.
    gui_attr  — если задано, сохранить IntVar в gui.<gui_attr>
                (для обновления значения извне).
    Возвращает созданный tk.Spinbox.
    """
    row = tk.Frame(parent, bg='#ecf0f1')
    row.pack(anchor='w', pady=(4, 0))

    tk.Label(
        row,
        text=label_text,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    var = tk.IntVar(value=int(gui.settings_data.get(key, default)))
    max_digits = len(str(max_val))

    spin = tk.Spinbox(
        row,
        from_=min_val, to=max_val, increment=increment,
        textvariable=var,
        width=5,
        font=('Consolas', 10),
        validate='key',
        validatecommand=(gui.root.register(_make_int_validator(max_digits)), '%P'),
        command=lambda: _on_spin_change(gui, key, var, min_val, max_val)
    )
    spin.pack(side=tk.LEFT, padx=(5, 5))
    spin.bind(
        '<Return>',
        lambda e: _on_spin_change(gui, key, var, min_val, max_val)
    )
    spin.bind(
        '<FocusOut>',
        lambda e: _on_spin_change(gui, key, var, min_val, max_val)
    )

    tk.Label(
        row,
        text=f'({min_val}–{max_val})',
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        fg='#7f8c8d',
    ).pack(side=tk.LEFT)

    if gui_attr:
        setattr(gui, gui_attr, var)

    return spin


def build_settings_tab(gui):
    """Построить вкладку «Настройки» внутри gui.tab_settings."""
    tab = gui.tab_settings

    outer = _build_scroll_area(tab)

    # Секции. Каждая возвращает словарь {имя_атрибута_gui: переменная}.
    vars_collected = {}
    vars_collected.update(_build_commit_section(outer, gui))
    vars_collected.update(_build_archive_section(outer, gui))
    vars_collected.update(_build_files_section(outer, gui))
    vars_collected.update(_build_editor_section(outer, gui))
    vars_collected.update(_build_notify_section(outer, gui))
    vars_collected.update(_build_reset_section(outer, gui))

    # Разложить ссылки по gui для возможного обновления извне.
    # Переменные спинбоксов сохраняются внутри _make_spinbox через gui_attr,
    # здесь только остальные (галочки, поля, комбобоксы).
    for attr_name, var in vars_collected.items():
        setattr(gui, attr_name, var)

    # Первичная установка видимости блока облака
    _update_cloud_block_visibility(gui)


def _build_scroll_area(tab):
    """Создать область прокрутки (canvas + scrollbar + outer) внутри tab.

    Возвращает outer — Frame, в который секции упаковывают своё содержимое.
    """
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

    return outer


def _build_commit_section(parent, gui):
    """Секция «Коммит». Возвращает словарь переменных для gui."""
    # ==================== Раздел «Коммит» ====================
    commit_frame = tk.LabelFrame(
        parent,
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

    validate_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('validate_commit_form', True))
    )
    validate_check = tk.Checkbutton(
        commit_frame,
        text='Проверять заполнение полей формы коммита',
        variable=validate_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(
            gui, 'validate_commit_form', validate_var.get()
        )
    )
    validate_check.pack(anchor='w')

    # --- Режим проверки синтаксиса ---
    mode_row = tk.Frame(commit_frame, bg='#ecf0f1')
    mode_row.pack(anchor='w', pady=(8, 0))

    tk.Label(
        mode_row,
        text='Проверка синтаксиса:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
    ).pack(side=tk.LEFT)

    syntax_mode_var = tk.StringVar(
        value=str(gui.settings_data.get('syntax_check_mode', 'full'))
    )
    syntax_mode_combo = ttk.Combobox(
        mode_row,
        textvariable=syntax_mode_var,
        values=['full', 'dynamic'],
        state='readonly',
        width=10,
        font=('Consolas', 10),
    )
    syntax_mode_combo.pack(side=tk.LEFT, padx=(5, 5))
    
    # Привязка к сохранению
    syntax_mode_combo.bind(
        '<<ComboboxSelected>>',
        lambda e: _on_change(gui, 'syntax_check_mode', syntax_mode_var.get())
    )

    tk.Label(
        mode_row,
        text='(full — весь проект, dynamic — только изменённые)',
        bg='#ecf0f1',
        font=('Segoe UI', 9),
        fg='#7f8c8d',
    ).pack(side=tk.LEFT)

    return {
        'settings_confirm_var': confirm_var,
        'settings_validate_commit_var': validate_var,
        'settings_syntax_mode_var': syntax_mode_var,
    }


def _build_archive_section(parent, gui):
    """Секция «Архив». Возвращает словарь переменных для gui."""
    # ==================== Раздел «Архив» ====================
    archive_frame = tk.LabelFrame(
        parent,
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
    _make_spinbox(
        archive_frame, gui, 'Интервал, мин:',
        'archive_interval_minutes', 15, 120, 60,
        increment=5, gui_attr='settings_archive_interval_var'
    )

    # --- Отложить (спинбокс) ---
    _make_spinbox(
        archive_frame, gui, 'Отложить, мин:',
        'archive_snooze_minutes', 5, 120, 15,
        increment=5, gui_attr='settings_archive_snooze_var'
    )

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

    _make_spinbox(
        archive_frame, gui, 'Хранить, шт:',
        'archive_prune_keep', 1, 1000, 20,
        gui_attr='settings_archive_prune_keep_var'
    )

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

    return {
        'settings_archive_enabled_var': archive_enabled_var,
        'settings_archive_on_close_var': archive_on_close_var,
        'settings_archive_on_close_ask_var': archive_on_close_ask_var,
        'settings_archive_prune_enabled_var': archive_prune_enabled_var,
        'settings_cloud_enabled_var': cloud_enabled_var,
        'settings_cloud_dir_var': cloud_dir_var,
        'settings_cloud_status_var': cloud_status_var,
        'settings_cloud_block_frame': cloud_block_frame,
        'settings_journal_var': journal_var,
    }


def _build_files_section(parent, gui):
    """Секция «Файлы». Возвращает словарь переменных для gui."""
    # ==================== Раздел «Файлы» ====================
    files_frame = tk.LabelFrame(
        parent,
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

    _make_spinbox(
        files_frame, gui, 'Разворачивать на, ур:',
        'files_expand_level', 0, 5, 1,
        gui_attr='settings_files_expand_level_var'
    )

    return {
        'settings_files_show_hidden_var': files_show_hidden_var,
    }


def _build_editor_section(parent, gui):
    """Секция «Редактор». Возвращает словарь переменных для gui."""
    # ==================== Раздел «Редактор» ====================
    editor_frame = tk.LabelFrame(
        parent,
        text='Редактор',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10, pady=10
    )
    editor_frame.pack(fill=tk.X, pady=(0, 15))

    read_only_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('editor_read_only', False))
    )
    tk.Checkbutton(
        editor_frame,
        text='Только чтение',
        variable=read_only_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'editor_read_only', read_only_var.get())
    ).pack(anchor='w')

    clear_before_show_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('console_clear_before_show', True))
    )
    tk.Checkbutton(
        editor_frame,
        text='Очищать консоль перед выводом листинга',
        variable=clear_before_show_var,
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
        command=lambda: _on_change(gui, 'console_clear_before_show', clear_before_show_var.get())
    ).pack(anchor='w')

    return {
        'settings_editor_read_only_var': read_only_var,
        'settings_console_clear_before_show_var': clear_before_show_var,
    }


def _build_notify_section(parent, gui):
    """Секция «Уведомления». Возвращает словарь переменных для gui."""
    # ==================== Раздел «Уведомления» ====================
    notify_frame = tk.LabelFrame(
        parent,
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

    return {
        'settings_statusbar_var': statusbar_var,
        'settings_messagebox_var': messagebox_var,
    }


def _build_reset_section(parent, gui):
    """Секция «Сброс». Возвращает пустой словарь (нет переменных)."""
    # ==================== Раздел «Сброс» ====================
    reset_frame = tk.LabelFrame(
        parent,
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

    return {}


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

    # «Показывать служебные папки» — применяем к дереву сразу,
    # без перезапуска. explorer умеет set_show_hidden + invalidate.
    if key == 'files_show_hidden' and hasattr(gui, 'files_tree_widget'):
        try:
            gui.files_tree_widget.apply_show_hidden(bool(value))
        except Exception:
            pass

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
    if hasattr(gui, 'settings_validate_commit_var'):
        gui.settings_validate_commit_var.set(
            gui.settings_data.get('validate_commit_form', True)
        )
    if hasattr(gui, 'tests_before_commit_var'):
        gui.tests_before_commit_var.set(gui.settings_data['tests_before_commit'])
    if hasattr(gui, 'settings_syntax_mode_var'):
        gui.settings_syntax_mode_var.set(gui.settings_data['syntax_check_mode'])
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

    if hasattr(gui, 'settings_editor_read_only_var'):
        gui.settings_editor_read_only_var.set(gui.settings_data['editor_read_only'])
    if hasattr(gui, 'settings_console_clear_before_show_var'):
        gui.settings_console_clear_before_show_var.set(gui.settings_data['console_clear_before_show'])

    if hasattr(gui, 'settings_statusbar_var'):
        gui.settings_statusbar_var.set(gui.settings_data['notify_statusbar'])
    if hasattr(gui, 'settings_messagebox_var'):
        gui.settings_messagebox_var.set(gui.settings_data['notify_messagebox'])

    # Пересчитать видимость блока облака после сброса
    _update_cloud_block_visibility(gui)

    gui.status_bar.config(text='Настройки сброшены к умолчанию')