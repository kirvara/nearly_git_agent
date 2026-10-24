# -*- coding: utf-8 -*-
"""
Тулбар вкладки «Редактор».

Класс EditorToolbar: кнопки редактирования + индикатор раскладки + поиск + позиция курсора.

Компоновка:
    ● РУС  [💾 Сохранить] [↶ Отменить] [✗ Закрыть]  (распорка)  Стр. N стлб. M  [⚙ Проверить синтаксис] [🔍 Поиск]
    (при нажатии Поиск появляется панель: [Поиск: ___] [Далее] [Ранее] [✖] [Строка: _] [Перейти])

Тулбар — только каркас: кнопки вызывают колбэки, логика
живет в EditableController (ui/editor/editable.py).

Принцип: ядро владеет состоянием, GUI отображает.
show_search/hide_search — только визуал, без уведомления.
Клик «Поиск» и ✖ — событие в ядро через _on_search_toggle.
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


# Высота панели.
HEIGHT = 50


class EditorToolbar:
    """Верхняя панель вкладки «Редактор»."""

    def __init__(self, parent, gui,
                 on_save=None,
                 on_undo=None,
                 on_close=None,
                 on_search=None,  # Оставлено для совместимости
                 on_check_syntax=None,
                 on_search_toggle=None,
                 on_search_next=None,
                 on_search_prev=None,
                 on_go_to_line=None):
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

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=HEIGHT)
        self.frame.pack_propagate(False)

        # ==================== Панель поиска (скрытая) ====================
        self.search_frame = tk.Frame(self.frame, bg='#34495e', height=40)
        self.search_frame.pack_propagate(False)

        tk.Label(self.search_frame, text='Поиск:', bg='#34495e', fg='white', font=('Segoe UI', 10)).pack(side=tk.LEFT, padx=(10, 5))

        self.search_entry = tk.Entry(self.search_frame, font=('Consolas', 10), width=30)
        self.search_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self.search_entry.bind('<Return>', lambda e: self._on_search_next() if self._on_search_next else None)

        # Кнопки навигации
        self.btn_search_next = tk.Button(self.search_frame, text='Далее', command=lambda: self._on_search_next() if self._on_search_next else None, bg='#3498db', fg='white', bd=0, padx=10)
        self.btn_search_next.pack(side=tk.LEFT, padx=2)

        self.btn_search_prev = tk.Button(self.search_frame, text='Ранее', command=lambda: self._on_search_prev() if self._on_search_prev else None, bg='#3498db', fg='white', bd=0, padx=10)
        self.btn_search_prev.pack(side=tk.LEFT, padx=2)

        # Кнопка закрытия поиска: событие в ядро (False = "скрой")
        tk.Button(
            self.search_frame, text='✖',
            command=lambda: self._on_search_toggle(False) if self._on_search_toggle else self.hide_search(),
            bg='#e74c3c', fg='white', bd=0, padx=10,
        ).pack(side=tk.LEFT, padx=5)

        # === Переход на строку ===
        tk.Label(self.search_frame, text='Строка:', bg='#34495e', fg='white', font=('Segoe UI', 10)).pack(side=tk.LEFT, padx=(20, 5))
        self.line_entry = tk.Entry(self.search_frame, font=('Consolas', 10), width=5)
        self.line_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self.line_entry.bind('<Return>', lambda e: self._on_go_to_line() if self._on_go_to_line else None)
        self.btn_go_to_line = tk.Button(self.search_frame, text='Перейти', command=lambda: self._on_go_to_line() if self._on_go_to_line else None, bg='#3498db', fg='white', bd=0, padx=10)
        self.btn_go_to_line.pack(side=tk.LEFT, padx=2)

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

        # --- Группа 2: кнопка «Проверить синтаксис» ---
        self.btn_check_syntax = self._make_btn(
            self.row, '⚙ Проверить синтаксис',
            lambda: self._on_check_syntax() if self._on_check_syntax else None,
        )
        self.btn_check_syntax.pack(side=tk.LEFT, padx=(5, 5), pady=8)
        self._set_btn_disabled(self.btn_check_syntax)

        # --- Группа 2: кнопка «Поиск» ---
        # Клик — событие в ядро: _on_search_toggle(None) = "переключи сам".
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

    def set_position(self, line, col):
        """Обновить отображение позиции курсора (Стр. N стлб. M)."""
        try:
            self.position_label.config(text=f'Стр. {int(line)} стлб. {int(col)}')
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Публичный интерфейс: панель поиска
    # ------------------------------------------------------------------

    def show_search(self):
        """Показать панель поиска (только визуал, без уведомления ядра)."""
        self.search_frame.pack(side=tk.TOP, fill=tk.X, before=self.row)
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

    def _make_btn(self, parent, text, cmd):
        return tk.Button(
            parent, text=text, command=cmd,
            bg='#3498db', fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=15, bd=0,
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