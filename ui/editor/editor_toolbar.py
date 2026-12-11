"""
Тулбар вкладки «Редактор».

Класс EditorToolbar: кнопки редактирования + индикатор раскладки
+ поиск + позиция курсора + кнопка «Просмотр» для md-файлов.

Компоновка:
    ● РУС  [💾 Сохранить] [↶ Отменить] [✗ Закрыть] [👁 Просмотр]
    [Стиль ▾] [Размер ▾] [Ж] [К] [ЖК] [Код] [• Список] [1. Список]
    (распорка)  Стр. N стлб. M
    [⚙ Проверить синтаксис] [🔍 Поиск]

Кнопка «Просмотр» появляется только когда в редакторе загружен
md-файл (set_preview_visible); для остальных файлов её нет.

При показе панели поиска строка с кнопками заменяется на:
    Поиск: [поле] [Далее] [Ранее] [✖]   Строка: [поле] [Перейти]
    (распорка) Стр. N стлб. M

Тулбар — только каркас: кнопки вызывают колбэки, логика
живет в EditableController (ui/editor/controller.py).
"""


import tkinter as tk
from tkinter import ttk

from ui.layout import attach_layout_indicator
from ui.text_helpers import attach_entry_context_menu, attach_entry_copy_bindings

# Высота панели.
HEIGHT = 50


class EditorToolbar:
    """Верхняя панель вкладки «Редактор»."""

    def __init__(self, parent, gui,
                 on_save=None,
                 on_undo=None,
                 on_close=None,
                 on_search=None,
                 on_check_syntax=None,
                 on_search_toggle=None,
                 on_search_next=None,
                 on_search_prev=None,
                 on_go_to_line=None,
                 on_format=None,
                 on_size=None,
                 on_code=None,
                 on_lists=None,
                 on_preview=None):
        self._gui = gui
        self._on_save = on_save
        self._on_undo = on_undo
        self._on_close = on_close
        self._on_search = on_search
        self._on_check_syntax = on_check_syntax
        self._on_search_toggle = on_search_toggle
        self._on_search_next = on_search_next
        self._on_search_prev = on_search_prev
        self._on_go_to_line = on_go_to_line
        self._on_format = on_format
        self._on_size = on_size
        self._on_code = on_code
        self._on_lists = on_lists
        self._on_preview = on_preview

        # Список для хранения кнопок форматирования (для массового отключения)
        self._format_buttons = []

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=HEIGHT)
        self.frame.pack_propagate(False)

        # ==================== Панель поиска (скрытая) ====================
        self.search_frame = tk.Frame(self.frame, bg='#34495e', height=40)
        self.search_frame.pack_propagate(False)

        tk.Label(
            self.search_frame, text='Поиск:',
            bg='#34495e', fg='white', font=('Segoe UI', 10),
        ).pack(side=tk.LEFT, padx=(10, 5))

        self.search_entry = tk.Entry(self.search_frame, font=('Consolas', 10), width=30)
        self.search_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self.search_entry.bind(
            '<Return>',
            lambda e: self._on_search_next() if self._on_search_next else None,
        )
        attach_entry_context_menu(self.search_entry, self.frame)
        attach_entry_copy_bindings(self.search_entry, self.frame)

        # Кнопки навигации
        self.btn_search_next = tk.Button(
            self.search_frame, text='Далее',
            command=lambda: self._on_search_next() if self._on_search_next else None,
            bg='#3498db', fg='white', bd=0, padx=10,
        )
        self.btn_search_next.pack(side=tk.LEFT, padx=2)

        self.btn_search_prev = tk.Button(
            self.search_frame, text='Ранее',
            command=lambda: self._on_search_prev() if self._on_search_prev else None,
            bg='#3498db', fg='white', bd=0, padx=10,
        )
        self.btn_search_prev.pack(side=tk.LEFT, padx=2)

        # Кнопка закрытия поиска: событие в ядро (False = "скрой")
        tk.Button(
            self.search_frame, text='✖',
            command=lambda: (self._on_search_toggle(False)
                             if self._on_search_toggle else self.hide_search()),
            bg='#e74c3c', fg='white', bd=0, padx=10,
        ).pack(side=tk.LEFT, padx=5)

        # === Переход на строку ===
        tk.Label(
            self.search_frame, text='Строка:',
            bg='#34495e', fg='white', font=('Segoe UI', 10),
        ).pack(side=tk.LEFT, padx=(20, 5))
        self.line_entry = tk.Entry(self.search_frame, font=('Consolas', 10), width=5)
        self.line_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self.line_entry.bind(
            '<Return>',
            lambda e: self._on_go_to_line() if self._on_go_to_line else None,
        )
        self.btn_go_to_line = tk.Button(
            self.search_frame, text='Перейти',
            command=lambda: self._on_go_to_line() if self._on_go_to_line else None,
            bg='#3498db', fg='white', bd=0, padx=10,
        )
        self.btn_go_to_line.pack(side=tk.LEFT, padx=2)

        # Распорка: отделяет поле перехода по номеру строки
        # от показателя позиции курсора (чтобы не путались).
        tk.Frame(self.search_frame, bg='#34495e', width=20).pack(side=tk.LEFT)

        # Позиция курсора в режиме поиска (дублирует position_label из row,
        # потому что при показанной search_frame основная строка не видна).
        self.search_position_label = tk.Label(
            self.search_frame,
            text='Стр. 1 стлб. 1',
            bg='#34495e',
            fg='#ecf0f1',
            font=('Consolas', 9),
            padx=10,
        )
        self.search_position_label.pack(side=tk.LEFT, padx=(5, 5), pady=5)

        # ==================== Основная строка ====================
        self.row = tk.Frame(self.frame, bg='#34495e', height=50)
        self.row.pack(side=tk.TOP, fill=tk.X)
        self.row.pack_propagate(False)

        # --- Индикатор раскладки (слева, в начале) ---
        attach_layout_indicator(self.row, gui, bg='#34495e')

        # --- Группа 1: кнопки редактирования ---
        self.btn_save = self._make_btn(
            self.row, '💾 Сохранить',
            lambda: self._on_save() if self._on_save else None,
        )
        self.btn_save.pack(side=tk.LEFT, padx=(15, 5), pady=8)

        self.btn_undo = self._make_btn(
            self.row, '↶ Отменить',
            lambda: self._on_undo() if self._on_undo else None,
        )
        self.btn_undo.pack(side=tk.LEFT, padx=5, pady=8)

        self.btn_close = self._make_btn(
            self.row, '✗ Закрыть',
            lambda: self._on_close() if self._on_close else None,
        )
        self.btn_close.pack(side=tk.LEFT, padx=5, pady=8)

        # Кнопка «Просмотр»: видна только когда в редакторе загружен
        # md-файл (см. set_preview_visible). Изначально НЕ запакована —
        # элемента нет вовсе, а не серая.
        self.btn_preview = self._make_btn(
            self.row, '👁 Просмотр',
            lambda: self._on_preview() if self._on_preview else None,
        )

        # --- Группа 2: форматирование ---
        tk.Frame(self.row, bg='#34495e', width=10).pack(side=tk.LEFT)

        # Стиль (выпадающий список вместо H1-H4)
        self.style_var = tk.StringVar(value='Обычный')
        self.style_combo = ttk.Combobox(
            self.row, textvariable=self.style_var,
            values=('Обычный', 'H1', 'H2', 'H3', 'H4'),
            state='readonly', width=8,
            font=('Segoe UI', 9),
        )
        self.style_combo.pack(side=tk.LEFT, padx=(0, 1), pady=8)
        self.style_combo.bind('<<ComboboxSelected>>', self._on_style_selected)

        # Размер шрифта (10–18 pt)
        self.size_var = tk.StringVar(value='12')
        self.size_combo = ttk.Combobox(
            self.row, textvariable=self.size_var,
            values=tuple(str(s) for s in range(10, 19)),
            state='readonly', width=4,
            font=('Segoe UI', 9),
        )
        self.size_combo.pack(side=tk.LEFT, padx=(1, 0), pady=8)
        self.size_combo.bind('<<ComboboxSelected>>', self._on_size_selected)

        tk.Frame(self.row, bg='#34495e', width=5).pack(side=tk.LEFT)

        # Жирный, Курсив, Жирный Курсив
        btn_bold = self._make_btn(
            self.row, 'Ж',
            lambda: self._on_format('bold') if self._on_format else None,
            padx=8,
        )
        btn_bold.pack(side=tk.LEFT, padx=1, pady=8)
        self._format_buttons.append(btn_bold)

        btn_italic = self._make_btn(
            self.row, 'К',
            lambda: self._on_format('italic') if self._on_format else None,
            padx=8,
        )
        btn_italic.pack(side=tk.LEFT, padx=1, pady=8)
        self._format_buttons.append(btn_italic)

        btn_bi = self._make_btn(
            self.row, 'ЖК',
            lambda: self._on_format('bold_italic') if self._on_format else None,
            padx=8,
        )
        btn_bi.pack(side=tk.LEFT, padx=1, pady=8)
        self._format_buttons.append(btn_bi)

        # Кнопка "Код"
        btn_code = self._make_btn(
            self.row, 'Код',
            lambda: self._on_code() if self._on_code else None,
            padx=8,
        )
        btn_code.pack(side=tk.LEFT, padx=(8, 1), pady=8)
        self._format_buttons.append(btn_code)

        # Кнопки списков: обе работают через один колбэк on_lists(kind)
        btn_ul = self._make_btn(
            self.row, '• Список',
            lambda: self._on_lists('bullet') if self._on_lists else None,
            padx=8,
        )
        btn_ul.pack(side=tk.LEFT, padx=(8, 1), pady=8)
        self._format_buttons.append(btn_ul)

        btn_ol = self._make_btn(
            self.row, '1. Список',
            lambda: self._on_lists('numbered') if self._on_lists else None,
            padx=8,
        )
        btn_ol.pack(side=tk.LEFT, padx=1, pady=8)
        self._format_buttons.append(btn_ol)

        # --- Распорка ---
        spacer = tk.Frame(self.row, bg='#34495e')
        spacer.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # --- Позиция курсора (не кликабельно, только отображение) ---
        self.position_label = tk.Label(
            self.row,
            text='Стр. 1 стлб. 1',
            bg='#34495e',
            fg='#ecf0f1',
            font=('Consolas', 9),
            padx=10,
        )
        self.position_label.pack(side=tk.LEFT, padx=(5, 5), pady=8)

        # --- Группа 3: кнопка «Проверить синтаксис» ---
        self.btn_check_syntax = self._make_btn(
            self.row, '⚙ Проверить синтаксис',
            lambda: self._on_check_syntax() if self._on_check_syntax else None,
        )
        self.btn_check_syntax.pack(side=tk.LEFT, padx=(5, 5), pady=8)
        self._set_btn_disabled(self.btn_check_syntax)

        # --- Группа 3: кнопка «Поиск» ---
        self.btn_search = self._make_btn(
            self.row, '🔍 Поиск',
            lambda: self._on_search_toggle(None) if self._on_search_toggle else None,
        )
        self.btn_search.pack(side=tk.LEFT, padx=(5, 15), pady=8)

    # ------------------------------------------------------------------
    # Публичный интерфейс: состояния кнопок
    # ------------------------------------------------------------------

    def set_save_enabled(self, enabled):
        """Включить/выключить кнопку «Сохранить»."""
        if enabled:
            self._set_btn_enabled(self.btn_save)
        else:
            self._set_btn_disabled(self.btn_save)

    def set_undo_enabled(self, enabled):
        """Включить/выключить кнопку «Отменить»."""
        if enabled:
            self._set_btn_enabled(self.btn_undo)
        else:
            self._set_btn_disabled(self.btn_undo)

    def set_close_enabled(self, enabled):
        """Включить/выключить кнопку «Закрыть»."""
        if enabled:
            self._set_btn_enabled(self.btn_close)
        else:
            self._set_btn_disabled(self.btn_close)

    def set_preview_visible(self, visible):
        """Показать/скрыть кнопку «Просмотр» (только для md-файлов)."""
        if visible:
            self.btn_preview.pack(side=tk.LEFT, padx=5, pady=8,
                                  after=self.btn_close)
        else:
            self.btn_preview.pack_forget()

    def set_search_enabled(self, enabled):
        """Включить/выключить кнопку «Поиск»."""
        if enabled:
            self._set_btn_enabled(self.btn_search)
        else:
            self._set_btn_disabled(self.btn_search)

    def set_check_syntax_enabled(self, enabled):
        """Включить/выключить кнопку «Проверить синтаксис»."""
        if enabled:
            self._set_btn_enabled(self.btn_check_syntax)
        else:
            self._set_btn_disabled(self.btn_check_syntax)

    def set_format_enabled(self, enabled):
        """Включить/выключить все элементы форматирования.

        Касается комбобоксов и кнопок Ж, К, ЖК, Код, • Список, 1. Список.
        """
        self.style_combo.config(state='readonly' if enabled else tk.DISABLED)
        self.size_combo.config(state='readonly' if enabled else tk.DISABLED)
        for btn in self._format_buttons:
            if enabled:
                self._set_btn_enabled(btn)
            else:
                self._set_btn_disabled(btn)

    def set_position(self, line, col):
        """Обновить отображение позиции курсора (Стр. N стлб. M).

        Пишем в оба label: основной (row) и search_position_label
        (виден только при показанной панели поиска).
        """
        text = f'Стр. {int(line)} стлб. {int(col)}'
        try:
            self.position_label.config(text=text)
        except Exception:
            pass
        try:
            self.search_position_label.config(text=text)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Публичный интерфейс: панель поиска
    # ------------------------------------------------------------------

    def show_search(self):
        """Показать панель поиска (только визуал, без уведомления ядра)."""
        self.search_frame.pack(side=tk.TOP, fill=tk.X, before=self.row)
        # Синхронизируем позицию: в режиме поиска основная строка
        # тулбара не видна, поэтому дублируем значение сюда.
        try:
            self.search_position_label.config(
                text=self.position_label.cget('text')
            )
        except Exception:
            pass
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def hide_search(self):
        """Скрыть панель поиска (только визуал, без уведомления ядра)."""
        self.search_frame.pack_forget()

    def get_search_query(self):
        """Вернуть текущий поисковый запрос."""
        return self.search_entry.get().strip()

    def get_line_number(self):
        """Вернуть номер строки для перехода."""
        return self.line_entry.get().strip()

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------

    def _on_style_selected(self, event=None):
        """Выбор стиля в Combobox → колбэк ядра."""
        if not self._on_format:
            return
        value = self.style_var.get()
        # 'Обычный' → 'normal', иначе 'H1'..'H4'
        self._on_format('normal' if value == 'Обычный' else value)

    def _on_size_selected(self, event=None):
        """Выбор размера в Combobox → колбэк ядра."""
        if not self._on_size:
            return
        try:
            self._on_size(int(self.size_var.get()))
        except (TypeError, ValueError):
            pass

    def _make_btn(self, parent, text, cmd, padx=15):
        return tk.Button(
            parent, text=text, command=cmd,
            bg='#3498db', fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=padx, bd=0,
            activebackground='#2980b9', activeforeground='white',
            cursor='hand2',
        )

    def _set_btn_disabled(self, btn):
        """Сделать кнопку неактивной (серая)."""
        btn.config(state=tk.DISABLED,
                   bg='#7f8c8d',
                   activebackground='#7f8c8d')

    def _set_btn_enabled(self, btn):
        """Сделать кнопку активной (синяя)."""
        btn.config(state=tk.NORMAL,
                   bg='#3498db',
                   activebackground='#2980b9')
