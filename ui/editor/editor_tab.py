"""Вкладка «Редактор» для NearlyGitAgent GUI."""

import tkinter as tk
from tkinter import ttk

from ui.editor.editable import EditableController
from ui.editor.editor_toolbar import EditorToolbar
from ui.editor.preview import PreviewPanel
from ui.editor.status_edit import StatusEdit
from ui.help_window import HelpWindow

# ---------------------------------------------------------------------------
# Публичная функция
# ---------------------------------------------------------------------------

def build_editor_tab(gui):
    """Построить вкладку «Редактор» внутри gui.tab_editor."""
    tab = gui.tab_editor

    # ==================== Верхняя панель (тулбар) ====================
    toolbar = EditorToolbar(
        tab, gui,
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
        on_preview=None,
    )
    toolbar.frame.pack(fill=tk.X)

    toolbar.set_save_enabled(False)
    toolbar.set_undo_enabled(False)
    toolbar.set_close_enabled(False)

    # ==================== Панель формы (YAML) ====================
    form_frame = tk.Frame(tab, bg='#2c3e50', padx=10, pady=5)

    # Название
    tk.Label(
        form_frame, text="Название:",
        bg='#2c3e50', fg='#ecf0f1',
    ).pack(side=tk.LEFT, padx=(0, 5))
    title_var = tk.StringVar()
    title_entry = tk.Entry(form_frame, textvariable=title_var, width=40)
    title_entry.pack(side=tk.LEFT, padx=(0, 15))

    # Категория
    tk.Label(
        form_frame, text="Категория:",
        bg='#2c3e50', fg='#ecf0f1',
    ).pack(side=tk.LEFT, padx=(0, 5))
    category_var = tk.StringVar()
    category_combo = ttk.Combobox(
        form_frame, textvariable=category_var, width=15, state='readonly',
        values=['plans', 'instructions', 'capsules', 'schemas', 'commands']
    )
    category_combo.pack(side=tk.LEFT, padx=(0, 15))

    # Изначально панель скрыта
    form_frame.pack_forget()

    # ==================== Панель редактирования ====================
    panel = PreviewPanel(tab, root=gui.root)
    panel.widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    panel.set_text(
        'Файл не открыт.\n'
        'Выберите файл во вкладке «Файлы» и нажмите [✎ Редактор].\n',
        tag='dim',
    )

    # ==================== Статус-бар ====================
    status = StatusEdit(gui)

    # ==================== Сборщик ====================
    controller = EditableController(toolbar, panel, status, gui)

    # === ПЕРЕХВАТ ОТКРЫТИЯ ФАЙЛА (для показа формы) ===
    original_enter = controller.enter

    def custom_enter(full_path, rel_path):
        original_enter(full_path, rel_path)

        meta = panel.get_yaml_meta()
        if meta:
            title_var.set(meta.get('title', ''))
            category_var.set(meta.get('category', meta.get('type', 'plans')))
            form_frame.pack(fill=tk.X, before=panel.widget)
        else:
            form_frame.pack_forget()

        path = panel.get_full_path() or ''
        toolbar.set_preview_visible(path.lower().endswith('.md'))

    controller.enter = custom_enter

    # === ПЕРЕХВАТ ЗАКРЫТИЯ ФАЙЛА (для скрытия формы) ===
    original_close = controller.close_without_save

    def custom_close():
        original_close()
        toolbar.set_preview_visible(False)
        form_frame.pack_forget()

    controller.close_without_save = custom_close

    # === ПЕРЕХВАТ СОХРАНЕНИЯ (синхронизация формы и файла) ===
    original_save = controller.save

    def custom_save():
        # 1. Если форма видна — передаем данные в контроллер
        if form_frame.winfo_ismapped():
            controller.apply_form_data(
                title_var.get().strip(),
                category_var.get().strip(),
            )
        # 2. Вызываем оригинальное сохранение (которое пишет на диск)
        original_save()

    controller.save = custom_save

    # === Наблюдатели за формой ===
    def _on_form_change(*args):
        if panel.get_full_path() and form_frame.winfo_ismapped():
            controller.apply_form_data(
                title_var.get().strip(),
                category_var.get().strip(),
            )
            panel.mark_yaml_changed()

    title_var.trace_add('write', _on_form_change)
    category_var.trace_add('write', _on_form_change)

    # Подключаем колбэки кнопок тулбара (вызывается ОДИН раз)
    controller.wire()

    # === ПРИВЯЗКА ПОИСКА И ПЕРЕХОДА ===
    toolbar._on_search_toggle = controller.toggle_search
    toolbar._on_search_next = controller.search_next
    toolbar._on_search_prev = controller.search_prev
    toolbar._on_go_to_line = controller.go_to_line

    # === ПРИВЯЗКА ФОРМАТИРОВАНИЯ ===
    toolbar._on_format = controller.apply_format
    toolbar._on_size = controller.apply_size
    toolbar._on_code = controller.apply_code_block
    toolbar._on_lists = controller.apply_lists

    # === КНОПКА «ПРОСМОТР»: открыть md в читалке ===
    def _open_preview():
        path = panel.get_full_path()
        if path and path.lower().endswith('.md'):
            HelpWindow.open_path(gui.root, path)

    toolbar._on_preview = _open_preview

    # Восстанавливаем привязку кнопки Сохранить к нашему перехватчику
    toolbar.btn_save.config(command=controller.save)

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
    """Простой контейнер ссылок на части вкладки «Редактор»."""

    def __init__(self, frame, toolbar, panel, status, controller):
        self.frame = frame
        self.toolbar = toolbar
        self.panel = panel
        self.status = status
        self.controller = controller