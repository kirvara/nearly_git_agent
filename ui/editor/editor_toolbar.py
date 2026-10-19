# -*- coding: utf-8 -*-
"""
Тулбар вкладки «Редактор».

Класс EditorToolbar: кнопки редактирования + индикатор раскладки.

Компоновка:
    ● РУС  [💾 Сохранить] [↶ Отменить] [✗ Закрыть] [⚙ Проверить синтаксис] [🔍 Поиск]

Индикатор раскладки — слева (как в «Консоли» и «Файлах»).
Кнопки редактирования — группа 1.
Кнопки «Проверить синтаксис» и «Поиск» — группа 2 (справа).

Тулбар — только каркас: кнопки вызывают колбэки, логика
(сохранение, отмена, диалоги, проверка синтаксиса) живёт в EditableController
(ui/editor/editable.py, задача 1.3b.6-new).
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


# Высота панели.
HEIGHT = 50


class EditorToolbar:
    """Верхняя панель вкладки «Редактор».

    Использование:
        tb = EditorToolbar(parent, gui,
                           on_save=...,
                           on_undo=...,
                           on_close=...,
                           on_search=...,
                           on_check_syntax=...)
        tb.pack(fill=tk.X)
    """

    def __init__(self, parent, gui,
                 on_save=None,
                 on_undo=None,
                 on_close=None,
                 on_search=None,
                 on_check_syntax=None):
        self._gui = gui
        self._on_save = on_save
        self._on_undo = on_undo
        self._on_close = on_close
        self._on_search = on_search
        self._on_check_syntax = on_check_syntax

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=HEIGHT)
        self.frame.pack_propagate(False)

        # ==================== Единственная строка ====================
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

        # --- Группа 2: кнопка «Проверить синтаксис» ---
        self.btn_check_syntax = self._make_btn(
            self.row, '⚙ Проверить синтаксис',
            lambda: self._on_check_syntax() if self._on_check_syntax else None,
        )
        self.btn_check_syntax.pack(side=tk.LEFT, padx=(5, 5), pady=8)
        self._set_btn_disabled(self.btn_check_syntax)

        # --- Группа 2: кнопка «Поиск» ---
        self.btn_search = self._make_btn(
            self.row, '🔍 Поиск',
            lambda: self._on_search() if self._on_search else None,
        )
        self.btn_search.pack(side=tk.LEFT, padx=(5, 15), pady=8)
        self._set_btn_disabled(self.btn_search)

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