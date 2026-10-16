# -*- coding: utf-8 -*-
"""Вкладка «Редактор» для NearlyGitAgent GUI.

Использование из ui/gui.py:

    from ui.editor_tab import build_editor_tab
    ...
    self.tab_editor = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_editor, text='Редактор')
    build_editor_tab(self)

Вкладка только собирает: тулбар + панель редактирования + статус.
Логика (открытие файла, сохранение, диалоги) — в EditableController
(ui/editor/editable.py) и в gui.py.

Компоновка:
    [EditorToolbar]                    — сверху
    [PreviewPanel в editable]          — во весь остаток

Пока файл не открыт — панель показывает подсказку,
кнопки редактирования неактивны.
"""

import tkinter as tk

from ui.editor.editable import EditableController
from ui.editor.editor_toolbar import EditorToolbar
from ui.editor.preview import PreviewPanel
from ui.editor.status_edit import StatusEdit


# ---------------------------------------------------------------------------
# Публичная функция
# ---------------------------------------------------------------------------

def build_editor_tab(gui):
    """Построить вкладку «Редактор» внутри gui.tab_editor.

    Возвращает объект-контейнер с полями:
        frame      — tk.Frame вкладки
        toolbar    — EditorToolbar
        panel      — PreviewPanel
        status     — StatusEdit
        controller — EditableController
    """
    tab = gui.tab_editor

    # ==================== Верхняя панель (тулбар) ====================
    toolbar = EditorToolbar(
        tab, gui,
        on_save=None,       # подключается в controller.wire()
        on_undo=None,
        on_close=None,
        on_search=None,     # поиск — отдельная задача
    )
    toolbar.frame.pack(fill=tk.X)

    # Файл не открыт — кнопки редактирования неактивны.
    toolbar.set_save_enabled(False)
    toolbar.set_undo_enabled(False)
    toolbar.set_close_enabled(False)

    # ==================== Панель редактирования ====================
    panel = PreviewPanel(tab, root=gui.root)
    panel.widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    # Стартовое состояние: подсказка, read-only.
    panel.set_text(
        'Файл не открыт.\n'
        'Выберите файл во вкладке «Файлы» и нажмите [✎ Редактор].\n',
        tag='dim',
    )

    # ==================== Статус-бар ====================
    status = StatusEdit(gui)

    # ==================== Сборщик ====================
    controller = EditableController(toolbar, panel, status, gui)
    controller.wire()

    # ==================== Сохраняем ссылки в gui ====================
    gui.editor_toolbar = toolbar
    gui.editor_panel = panel
    gui.editor_status = status
    gui.editor_controller = controller

    # ==================== Контейнер ====================
    return EditorTab(
        frame=tab, toolbar=toolbar, panel=panel,
        status=status, controller=controller,
    )


# ---------------------------------------------------------------------------
# Контейнер
# ---------------------------------------------------------------------------

class EditorTab:
    """Простой контейнер ссылок на части вкладки «Редактор».

    Нужен, чтобы gui.py и EditableController могли обращаться
    к toolbar / panel / status, не лазая в gui.*.
    """

    def __init__(self, frame, toolbar, panel, status, controller):
        self.frame = frame
        self.toolbar = toolbar
        self.panel = panel
        self.status = status
        self.controller = controller