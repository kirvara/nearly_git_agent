"""
Верхняя панель вкладки «Файлы».

Класс FilesToolbar: кнопки + индикатор раскладки.

Компоновка (read-only):
    ● РУС  [Обновить] [Показать] [Копировать путь]   [✎ Редактор] [🔍 Поиск]

Компоновка (editable):
    ● РУС  [Обновить] [Показать] [Копировать путь]   [✎ Редактор] [🔍 Поиск]
           [💾 Сохранить] [↶ Отменить] [✗ Закрыть]

Индикатор раскладки — слева (как в «Консоли»).
Кнопки дерева (Обновить / Показать / Копировать путь) — группа 1.
Кнопки режима (Редактор / Поиск) — группа 2, прижаты вправо.

Вторая строка (кнопки редактора) появляется только в editable:
show_edit_row() / hide_edit_row(). Высота панели меняется
динамически: 50 в read-only, 90 в editable.
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


# Высота панели в разных режимах.
HEIGHT_READONLY = 50
HEIGHT_EDITABLE = 92


class FilesToolbar:
    """Верхняя панель вкладки «Файлы».

    Использование:
        tb = FilesToolbar(parent, gui,
                          on_refresh=...,
                          on_show=...,
                          on_copy_path=...,
                          on_editor_toggle=...,
                          on_search=...,
                          on_save=...,
                          on_undo=...,
                          on_close_edit=...)
        tb.pack(fill=tk.X)
    """

    def __init__(self, parent, gui,
                 on_refresh=None,
                 on_show=None,
                 on_copy_path=None,
                 on_editor_toggle=None,
                 on_search=None,
                 on_save=None,
                 on_undo=None,
                 on_close_edit=None):
        self._gui = gui
        self._on_refresh = on_refresh
        self._on_show = on_show
        self._on_copy_path = on_copy_path
        self._on_editor_toggle = on_editor_toggle
        self._on_search = on_search
        self._on_save = on_save
        self._on_undo = on_undo
        self._on_close_edit = on_close_edit

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=HEIGHT_READONLY)
        self.frame.pack_propagate(False)

        # ==================== Первая строка ====================
        self.row1 = tk.Frame(self.frame, bg='#34495e', height=50)
        self.row1.pack(side=tk.TOP, fill=tk.X)
        self.row1.pack_propagate(False)

        # --- Индикатор раскладки (слева, в начале) ---
        attach_layout_indicator(self.row1, gui, bg='#34495e')

        # --- Группа 1: кнопки дерева ---
        self.btn_refresh = self._make_btn(
            self.row1, 'Обновить',
            lambda: self._on_refresh() if self._on_refresh else None,
        )
        self.btn_refresh.pack(side=tk.LEFT, padx=(15, 5), pady=8)

        self.btn_show = self._make_btn(
            self.row1, 'Показать',
            lambda: self._on_show() if self._on_show else None,
        )
        self.btn_show.pack(side=tk.LEFT, padx=5, pady=8)

        self.btn_copy_path = self._make_btn(
            self.row1, 'Копировать путь',
            lambda: self._on_copy_path() if self._on_copy_path else None,
        )
        self.btn_copy_path.pack(side=tk.LEFT, padx=5, pady=8)

        # --- Распорка ---
        spacer = tk.Frame(self.row1, bg='#34495e')
        spacer.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # --- Группа 2: кнопки режима ---
        self.btn_editor = self._make_btn(
            self.row1, '✎ Редактор',
            lambda: self._on_editor_toggle() if self._on_editor_toggle else None,
        )
        self.btn_editor.pack(side=tk.LEFT, padx=5, pady=8)
        self._set_btn_disabled(self.btn_editor)

        self.btn_search = self._make_btn(
            self.row1, '🔍 Поиск',
            lambda: self._on_search() if self._on_search else None,
        )
        self.btn_search.pack(side=tk.LEFT, padx=(5, 15), pady=8)
        self._set_btn_disabled(self.btn_search)

        # ==================== Вторая строка (editable) ====================
        # Создаётся всегда, но изначально скрыта (pack_forget).
        self.row2 = tk.Frame(self.frame, bg='#34495e', height=42)
        # НЕ пакуем сейчас — show_edit_row() покажет.

        # Отступ слева — под кнопку «Обновить» первой строки.
        self._row2_pad = tk.Frame(self.row2, bg='#34495e', width=90)
        self._row2_pad.pack(side=tk.LEFT, fill=tk.Y)

        self.btn_save = self._make_btn(
            self.row2, '💾 Сохранить',
            lambda: self._on_save() if self._on_save else None,
        )
        self.btn_save.pack(side=tk.LEFT, padx=(5, 5), pady=6)

        self.btn_undo = self._make_btn(
            self.row2, '↶ Отменить',
            lambda: self._on_undo() if self._on_undo else None,
        )
        self.btn_undo.pack(side=tk.LEFT, padx=5, pady=6)

        self.btn_close_edit = self._make_btn(
            self.row2, '✗ Закрыть',
            lambda: self._on_close_edit() if self._on_close_edit else None,
        )
        self.btn_close_edit.pack(side=tk.LEFT, padx=(5, 15), pady=6)

    # ------------------------------------------------------------------
    # Публичный интерфейс: режим
    # ------------------------------------------------------------------

    def show_edit_row(self):
        """Показать вторую строку кнопок (editable)."""
        if not self.row2.winfo_ismapped():
            self.row2.pack(side=tk.TOP, fill=tk.X)
            self.frame.config(height=HEIGHT_EDITABLE)

    def hide_edit_row(self):
        """Скрыть вторую строку кнопок (read-only)."""
        if self.row2.winfo_ismapped():
            self.row2.pack_forget()
            self.frame.config(height=HEIGHT_READONLY)

    # ------------------------------------------------------------------
    # Публичный интерфейс: состояния кнопок
    # ------------------------------------------------------------------

    def set_editor_enabled(self, enabled):
        """Включить/выключить кнопку «Редактор»."""
        if enabled:
            self._set_btn_enabled(self.btn_editor)
        else:
            self._set_btn_disabled(self.btn_editor)

    def set_search_enabled(self, enabled):
        """Включить/выключить кнопку «Поиск»."""
        if enabled:
            self._set_btn_enabled(self.btn_search)
        else:
            self._set_btn_disabled(self.btn_search)

    def set_buttons_enabled(self, enabled):
        """Включить/выключить кнопки дерева.

        Используется при входе в editable — блокируем, чтобы
        пользователь случайно не переключил файл.
        """
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in (self.btn_refresh, self.btn_show, self.btn_copy_path):
            btn.config(state=state)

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