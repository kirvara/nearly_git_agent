"""
Верхняя панель вкладки «Файлы».

Класс FilesToolbar: кнопки + индикатор раскладки.

Компоновка (read-only):
    ● РУС  [Обновить] [Показать] [Копировать путь]   [✎ Редактор] [🔍 Поиск]

Компоновка (editable, появится на шаге 1.3b):
    ● РУС  [Обновить] [Показать] [Копировать путь]   [✎ Редактор] [🔍 Поиск]
           [💾 Сохранить] [↶ Отменить] [✗ Закрыть без сохранения]

Индикатор раскладки — слева (как в «Консоли»).
Кнопки дерева (Обновить / Показать / Копировать путь) — группа 1.
Кнопки режима (Редактор / Поиск) — группа 2, прижаты вправо.

[✎ Редактор] и [🔍 Поиск] пока disabled — логика на 1.3b
и в бэклоге соответственно.
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


class FilesToolbar:
    """Верхняя панель вкладки «Файлы».

    Использование:
        tb = FilesToolbar(parent, gui,
                          on_refresh=...,
                          on_show=...,
                          on_copy_path=...,
                          on_editor_toggle=...,
                          on_search=...)
        tb.pack(fill=tk.X)
    """

    def __init__(self, parent, gui,
                 on_refresh=None,
                 on_show=None,
                 on_copy_path=None,
                 on_editor_toggle=None,
                 on_search=None):
        self._gui = gui
        self._on_refresh = on_refresh
        self._on_show = on_show
        self._on_copy_path = on_copy_path
        self._on_editor_toggle = on_editor_toggle
        self._on_search = on_search

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=50)
        self.frame.pack_propagate(False)

        # --- Индикатор раскладки (слева, в начале) ---
        attach_layout_indicator(self.frame, gui, bg='#34495e')

        # --- Группа 1: кнопки дерева ---
        self.btn_refresh = self._make_btn(
            self.frame, 'Обновить',
            lambda: self._on_refresh() if self._on_refresh else None,
        )
        self.btn_refresh.pack(side=tk.LEFT, padx=(15, 5), pady=8)

        self.btn_show = self._make_btn(
            self.frame, 'Показать',
            lambda: self._on_show() if self._on_show else None,
        )
        self.btn_show.pack(side=tk.LEFT, padx=5, pady=8)

        self.btn_copy_path = self._make_btn(
            self.frame, 'Копировать путь',
            lambda: self._on_copy_path() if self._on_copy_path else None,
        )
        self.btn_copy_path.pack(side=tk.LEFT, padx=5, pady=8)

        # --- Распорка (разделяет группы 1 и 2) ---
        spacer = tk.Frame(self.frame, bg='#34495e')
        spacer.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # --- Группа 2: кнопки режима ---
        self.btn_editor = self._make_btn(
            self.frame, '✎ Редактор',
            lambda: self._on_editor_toggle() if self._on_editor_toggle else None,
        )
        self.btn_editor.pack(side=tk.LEFT, padx=5, pady=8)
        # По умолчанию выключена — логика на шаге 1.3b
        self._set_btn_disabled(self.btn_editor)

        self.btn_search = self._make_btn(
            self.frame, '🔍 Поиск',
            lambda: self._on_search() if self._on_search else None,
        )
        self.btn_search.pack(side=tk.LEFT, padx=(5, 15), pady=8)
        # Поиск — в бэклоге, пока выключен
        self._set_btn_disabled(self.btn_search)

    # ------------------------------------------------------------------
    # Публичный интерфейс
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