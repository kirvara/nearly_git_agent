"""
Верхняя панель вкладки «Файлы».

Класс FilesToolbar: кнопки + индикатор раскладки.
Пока только первая строка (read-only): Обновить, Показать,
Копировать путь, Редактор (disabled — логика на шаге 1.3b).

Вторая строка (кнопки редактора) появится в 1.3b.

Кнопки пакуются side=LEFT, индикатор раскладки — side=RIGHT.
Между ними распорка, чтобы индикатор всегда был прижат вправо.
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


class FilesToolbar:
    """Верхняя панель вкладки «Файлы».

    Использование:
        tb = FilesToolbar(parent,
                          on_refresh=...,
                          on_show=...,
                          on_copy_path=...,
                          on_editor_toggle=...)
        tb.pack(fill=tk.X)
    """

    def __init__(self, parent, gui,
                 on_refresh=None,
                 on_show=None,
                 on_copy_path=None,
                 on_editor_toggle=None):
        self._gui = gui
        self._on_refresh = on_refresh
        self._on_show = on_show
        self._on_copy_path = on_copy_path
        self._on_editor_toggle = on_editor_toggle

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=50)
        self.frame.pack_propagate(False)

        # --- Контейнер кнопок (слева) ---
        self.buttons_frame = tk.Frame(self.frame, bg='#34495e')
        self.buttons_frame.pack(side=tk.LEFT, fill=tk.X, expand=False)

        # --- Кнопки первой строки ---
        self.btn_refresh = self._make_btn(
            self.buttons_frame, 'Обновить',
            lambda: self._on_refresh() if self._on_refresh else None,
            '#3498db',
        )
        self.btn_refresh.pack(side=tk.LEFT, padx=(10, 5), pady=8)

        self.btn_show = self._make_btn(
            self.buttons_frame, 'Показать',
            lambda: self._on_show() if self._on_show else None,
            '#3498db',
        )
        self.btn_show.pack(side=tk.LEFT, padx=5, pady=8)

        self.btn_copy_path = self._make_btn(
            self.buttons_frame, 'Копировать путь',
            lambda: self._on_copy_path() if self._on_copy_path else None,
            '#3498db',
        )
        self.btn_copy_path.pack(side=tk.LEFT, padx=5, pady=8)

        # --- Кнопка Редактор (справа от кнопок первой строки) ---
        self.btn_editor = self._make_btn(
            self.buttons_frame, '✎ Редактор',
            lambda: self._on_editor_toggle() if self._on_editor_toggle else None,
            '#3498db',
        )
        self.btn_editor.pack(side=tk.LEFT, padx=(20, 5), pady=8)
        # По умолчанию выключена — логика включения на шаге 1.3b
        self.btn_editor.config(state=tk.DISABLED,
                               bg='#7f8c8d',
                               activebackground='#7f8c8d')

        # --- Распорка + индикатор раскладки (справа) ---
        # Распорка занимает свободное место, прижимая индикатор вправо.
        spacer = tk.Frame(self.frame, bg='#34495e')
        spacer.pack(side=tk.LEFT, fill=tk.X, expand=True)

        attach_layout_indicator(self.frame, gui, bg='#34495e')

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def set_editor_enabled(self, enabled):
        """Включить/выключить кнопку «Редактор»."""
        if enabled:
            self.btn_editor.config(state=tk.NORMAL,
                                   bg='#3498db',
                                   activebackground='#3498db')
        else:
            self.btn_editor.config(state=tk.DISABLED,
                                   bg='#7f8c8d',
                                   activebackground='#7f8c8d')

    def set_buttons_enabled(self, enabled):
        """Включить/выключить кнопки дерева (Обновить/Показать/Копировать)."""
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in (self.btn_refresh, self.btn_show, self.btn_copy_path):
            btn.config(state=state)

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------

    def _make_btn(self, parent, text, cmd, color):
        return tk.Button(
            parent, text=text, command=cmd,
            bg=color, fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=15, bd=0,
            activebackground=color, activeforeground='white',
            cursor='hand2',
        )