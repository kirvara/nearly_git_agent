"""
Верхняя панель вкладки «Файлы».

Класс FilesToolbar: кнопки + индикатор раскладки.

Компоновка (read-only):
    ● РУС  [📁 Проект][🗂 Vault] [➕ Новый]  [Обновить] [Показать] [Копировать путь]   [✎ Редактор] [🔍 Поиск]
"""

import tkinter as tk

from ui.layout import attach_layout_indicator


# Высота панели.
HEIGHT = 50


class FilesToolbar:
    """Верхняя панель вкладки «Файлы»."""

    def __init__(self, parent, gui,
                 on_refresh=None,
                 on_show=None,
                 on_copy_path=None,
                 on_editor_toggle=None,
                 on_search=None,
                 on_mode_switch=None,
                 on_new=None,           # <--- НОВЫЙ КОЛБЭК
                 on_save=None,
                 on_undo=None,
                 on_close_edit=None):
        self._gui = gui
        self._on_refresh = on_refresh
        self._on_show = on_show
        self._on_copy_path = on_copy_path
        self._on_editor_toggle = on_editor_toggle
        self._on_search = on_search
        self._on_mode_switch = on_mode_switch
        self._on_new = on_new
        self._on_save = on_save
        self._on_undo = on_undo
        self._on_close_edit = on_close_edit

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#34495e', height=HEIGHT)
        self.frame.pack_propagate(False)

        # ==================== Первая строка ====================
        self.row1 = tk.Frame(self.frame, bg='#34495e', height=50)
        self.row1.pack(side=tk.TOP, fill=tk.X)
        self.row1.pack_propagate(False)

        # --- Индикатор раскладки (слева) ---
        attach_layout_indicator(self.row1, gui, bg='#34495e')

        # ==================== Переключатель режима ====================
        self.btn_mode_project = self._make_btn(
            self.row1, '📁 Проект',
            lambda: self._on_mode_switch('project') if self._on_mode_switch else None,
        )
        self.btn_mode_project.pack(side=tk.LEFT, padx=(15, 0), pady=8)

        self.btn_mode_vault = self._make_btn(
            self.row1, '🗂 Хранилище',
            lambda: self._on_mode_switch('vault') if self._on_mode_switch else None,
        )
        self.btn_mode_vault.pack(side=tk.LEFT, padx=(0, 5), pady=8)

        # ==================== Группа 1: действия ====================
        self.btn_new = self._make_btn(
            self.row1, '➕ Новый',
            lambda: self._on_new() if self._on_new else None,
        )
        self.btn_new.pack(side=tk.LEFT, padx=(0, 15), pady=8)
        self.set_new_enabled(False)  # По умолчанию выключена (режим Проект)

        self.btn_refresh = self._make_btn(
            self.row1, 'Обновить',
            lambda: self._on_refresh() if self._on_refresh else None,
        )
        self.btn_refresh.pack(side=tk.LEFT, padx=(5, 5), pady=8)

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

        # ==================== Группа 2: режим работы ====================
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

        # Стартовое состояние: режим Проект
        self.set_mode('project')

    # ------------------------------------------------------------------
    # Публичный интерфейс: режимы
    # ------------------------------------------------------------------

    def set_mode(self, mode):
        """Подсветить активную кнопку переключателя.
        НЕ отключает кнопки (state=NORMAL), а только меняет цвет.
        """
        if mode == 'project':
            self._style_btn_active(self.btn_mode_project)
            self._style_btn_inactive(self.btn_mode_vault)
            self.set_new_enabled(False)
        else:
            self._style_btn_active(self.btn_mode_vault)
            self._style_btn_inactive(self.btn_mode_project)
            self.set_new_enabled(True)

    def set_mode_enabled(self, enabled):
        """Включить/выключить переключатель режимов (когда в редакторе)."""
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in (self.btn_mode_project, self.btn_mode_vault):
            btn.config(state=state)

    def set_new_enabled(self, enabled):
        """Включить/выключить кнопку «Новый»."""
        if enabled:
            self._set_btn_enabled(self.btn_new)
        else:
            self._set_btn_disabled(self.btn_new)

    # ------------------------------------------------------------------
    # Публичный интерфейс: кнопки действий
    # ------------------------------------------------------------------

    def set_editor_enabled(self, enabled):
        if enabled:
            self._set_btn_enabled(self.btn_editor)
        else:
            self._set_btn_disabled(self.btn_editor)

    def set_search_enabled(self, enabled):
        if enabled:
            self._set_btn_enabled(self.btn_search)
        else:
            self._set_btn_disabled(self.btn_search)

    def set_buttons_enabled(self, enabled):
        """Включить/выключить кнопки действий."""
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

    def _style_btn_active(self, btn):
        """Активная кнопка переключателя (синяя)."""
        btn.config(
            state=tk.NORMAL,
            bg='#3498db',
            activebackground='#2980b9',
            fg='white'
        )

    def _style_btn_inactive(self, btn):
        """Неактивная кнопка переключателя (серая, но кликабельная)."""
        btn.config(
            state=tk.NORMAL,
            bg='#7f8c8d',
            activebackground='#95a5a6',
            fg='white'
        )

    def _set_btn_disabled(self, btn):
        """Сделать кнопку неактивной (серая, не кликабельная) для обычных кнопок."""
        btn.config(state=tk.DISABLED,
                   bg='#7f8c8d',
                   activebackground='#7f8c8d')

    def _set_btn_enabled(self, btn):
        """Сделать кнопку активной (синяя) для обычных кнопок."""
        btn.config(state=tk.NORMAL,
                   bg='#3498db',
                   activebackground='#2980b9')