"""Главное меню NearlyGitAgent GUI."""

import tkinter as tk


def create_menu(gui):
    """Создать главное меню в gui.root."""
    menubar = tk.Menu(gui.root)
    gui.root.config(menu=menubar)

    # ==================== Файл ====================
    file_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Файл', menu=file_menu)
    file_menu.add_command(label='Выход', command=gui.on_closing)
    file_menu.add_separator()
    file_menu.add_command(
        label='Перезапуск программы',
        command=gui._on_restart,
        accelerator='Ctrl+F5',
    )
    file_menu.add_separator()

    # Экспорт — Pro-функция
    if gui.is_pro:
        file_menu.add_command(
            label='Экспорт в Word (.docx)',
            command=lambda: _call_editor(gui, 'export_to_word'),
            state=tk.DISABLED,
        )
        file_menu.add_command(
            label='Экспорт в PDF (.pdf)',
            command=lambda: _call_editor(gui, 'export_to_pdf'),
            state=tk.DISABLED,
        )
    else:
        file_menu.add_command(
            label='Экспорт в Word (.docx) 🔒',
            command=lambda: _show_pro_warning(gui),
        )
        file_menu.add_command(
            label='Экспорт в PDF (.pdf) 🔒',
            command=lambda: _show_pro_warning(gui),
        )

    # ==================== Правка ====================
    edit_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Правка', menu=edit_menu)
    edit_menu.add_command(label='Вырезать', command=gui.edit_cut, accelerator='Ctrl+X')
    edit_menu.add_command(
        label='Копировать',
        command=gui.edit_copy,
        accelerator='Ctrl+C',
    )
    edit_menu.add_command(
        label='Вставить',
        command=gui.edit_paste,
        accelerator='Ctrl+V',
    )
    edit_menu.add_separator()
    edit_menu.add_command(
        label='Выделить всё',
        command=gui.edit_select_all,
        accelerator='Ctrl+A',
    )
    edit_menu.add_separator()
    edit_menu.add_command(
        label='Найти в выводе',
        command=gui.show_find_panel,
        accelerator='Ctrl+F',
    )
    edit_menu.add_command(label='Найти далее', command=gui.find_next, accelerator='F3')
    edit_menu.add_command(
        label='Найти ранее',
        command=gui.find_prev,
        accelerator='Shift+F3',
    )

    edit_menu.add_separator()
    edit_menu.add_command(
        label='Разбить по 80 символов',
        command=lambda: _call_editor(gui, 'format_80_chars'),
        state=tk.DISABLED,
    )

    old_postcommand = edit_menu.cget('postcommand')
    def combined_postcommand():
        if old_postcommand:
            gui.root.tk.call(old_postcommand)
        _update_edit_menu_state(gui, edit_menu)
    edit_menu.configure(postcommand=combined_postcommand)

    edit_menu.add_separator()
    edit_menu.add_separator()
    edit_menu.add_command(label='Корзина: восстановить…',
                          command=lambda: _call_repos(gui, 'restore_from_trash'))
    edit_menu.add_command(label='Корзина: удалить окончательно…',
                          command=lambda: _call_repos(gui, 'purge_from_trash'))
    edit_menu.add_command(label='Корзина: очистить мусор (нет папок)…',
                          command=lambda: _call_repos(gui, 'purge_missing_folders'))

    # ==================== Настройки ====================
    settings_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Настройки', menu=settings_menu)

    from ui.settings_commit_dialog import open_commit_settings_dialog
    settings_menu.add_command(
        label='Коммит...',
        command=lambda: open_commit_settings_dialog(gui),
    )

    from ui.settings_console_dialog import open_console_settings_dialog
    settings_menu.add_command(
        label='Консоль...',
        command=lambda: open_console_settings_dialog(gui),
    )

    from ui.settings_archive_dialog import open_archive_settings_dialog
    settings_menu.add_command(
        label='Архивация...',
        command=lambda: open_archive_settings_dialog(gui),
    )

    from ui.settings_interface_dialog import open_interface_settings_dialog
    settings_menu.add_command(
        label='Интерфейс...',
        command=lambda: open_interface_settings_dialog(gui),
    )
    from ui.settings_linter_dialog import open_linter_settings_dialog
    settings_menu.add_command(
        label='Линтер...',
        command=lambda: open_linter_settings_dialog(gui),
    )
    settings_menu.add_separator()

    from ui.settings_reset_dialog import open_reset_settings_dialog
    settings_menu.add_command(
        label='Сбросить всё к умолчанию...',
        command=lambda: open_reset_settings_dialog(gui),
    )

    # ==================== Архивация ====================
    archive_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Архивация', menu=archive_menu)
    archive_menu.add_command(
        label='Создать дельта-архив',
        command=lambda: run_archive_from_menu(gui),
    )
    archive_menu.add_command(
        label='Создать полный архив',
        command=lambda: run_full_archive_from_menu(gui),
    )

    # ==================== Помощь ====================
    from ui.help_window import HelpWindow

    help_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Помощь', menu=help_menu)

    # Содержание и руководство — на верхнем уровне меню.
    help_menu.add_command(
        label='Содержание',
        command=lambda: HelpWindow.open_section(gui.root, 'index.md'),
    )
    help_menu.add_command(
        label='Руководство пользователя',
        command=lambda: HelpWindow.open_section(gui.root, 'USER_GUIDE.md'),
    )

    # Разделы справки — каскад со страницами docs/help.
    sections_menu = tk.Menu(help_menu, tearoff=0)
    sections_menu.add_command(
        label='Вкладка Консоль',
        command=lambda: HelpWindow.open_section(gui.root, 'console.md'),
    )
    sections_menu.add_command(
        label='Безопасные команды (SAFE)',
        command=lambda: HelpWindow.open_section(gui.root, 'console_safe.md'),
    )
    sections_menu.add_command(
        label='Изменяющие команды (CHANGING)',
        command=lambda: HelpWindow.open_section(gui.root, 'console_changing.md'),
    )
    sections_menu.add_command(
        label='Необратимые команды (DANGEROUS)',
        command=lambda: HelpWindow.open_section(gui.root, 'console_dangerous.md'),
    )
    help_menu.add_cascade(label='Разделы справки', menu=sections_menu)

    # Документация уровня проекта — читается из корня проекта через
    # HelpWindow._resolve, копий в docs/help нет. ARCHITECTURE.md —
    # документ разработчика: пометка в метке; убрав — удалите один
    # блок docs_menu.add_command.
    docs_menu = tk.Menu(help_menu, tearoff=0)
    docs_menu.add_command(
        label='README',
        command=lambda: HelpWindow.open_section(gui.root, 'README.md'),
    )
    docs_menu.add_command(
        label='Архитектура (для разработчиков)',
        command=lambda: HelpWindow.open_section(gui.root, 'ARCHITECTURE.md'),
    )
    docs_menu.add_command(
        label='Конвенции проекта',
        command=lambda: HelpWindow.open_section(gui.root, 'CONVENTIONS.md'),
    )
    help_menu.add_cascade(label='Документация проекта', menu=docs_menu)

    help_menu.add_separator()
    help_menu.add_command(label='О программе', command=gui.show_about)

    gui._edit_menu = edit_menu


def _show_pro_warning(gui):
    """Показать ненавязчивое уведомление о необходимости Pro-версии."""
    from tkinter import messagebox
    messagebox.showinfo(
        'Pro-версия',
        'Эта функция доступна только в Pro-версии NGA.\n\n'
        'Подробности в файле README или на сайте разработчика.',
        parent=gui.root
    )


def _call_editor(gui, method_name: str):
    controller = getattr(gui, 'editor_controller', None)
    if controller:
        method = getattr(controller, method_name, None)
        if method:
            method()


def _update_edit_menu_state(gui, edit_menu):
    try:
        current_tab = gui.notebook.nametowidget(gui.notebook.select())
        is_editor = (current_tab == gui.tab_editor)
    except Exception:
        is_editor = False

    controller = getattr(gui, 'editor_controller', None)
    has_file = False
    has_selection = False

    if is_editor and controller:
        has_file = bool(controller._panel.get_full_path())
        has_selection = controller.has_selection()

    if is_editor and has_selection:
        edit_menu.entryconfigure('Разбить по 80 символов', state=tk.NORMAL)
    else:
        edit_menu.entryconfigure('Разбить по 80 символов', state=tk.DISABLED)

    try:
        menubar = edit_menu.master
        file_menu_index = menubar.index('Файл')
        if file_menu_index is not None:
            file_menu = menubar.nametowidget(menubar.entrycget(file_menu_index, 'menu'))

            # Проверяем, существует ли кнопка экспорта (в Free версии она с замком)
            if gui.is_pro:
                if is_editor and has_file:
                    file_menu.entryconfigure('Экспорт в Word (.docx)', state=tk.NORMAL)
                    file_menu.entryconfigure('Экспорт в PDF (.pdf)', state=tk.NORMAL)
                else:
                    file_menu.entryconfigure(
                        label='Экспорт в Word (.docx)',
                        state=tk.DISABLED,
                    )
    except Exception:
        pass

    _update_trash_items_state(gui, edit_menu)


def _repos_tab_active(gui) -> bool:
    try:
        current_tab = gui.notebook.nametowidget(gui.notebook.select())
        return current_tab == gui.tab_repos
    except Exception:
        return False


def _call_repos(gui, method_name: str):
    if not _repos_tab_active(gui):
        return
    tab = getattr(gui, 'repos_ui', None)
    if tab is None:
        tab = getattr(gui, 'repos_tab', None)
    if tab is None:
        return
    method = getattr(tab, method_name, None)
    if method is not None:
        method()


def _update_trash_items_state(gui, edit_menu):
    tab = getattr(gui, 'repos_ui', None)
    if tab is None:
        tab = getattr(gui, 'repos_tab', None)
    enabled = _repos_tab_active(gui) and tab is not None

    if not enabled:
        edit_menu.entryconfigure('Корзина: восстановить…', state=tk.DISABLED)
        edit_menu.entryconfigure('Корзина: удалить окончательно…', state=tk.DISABLED)
        edit_menu.entryconfigure(
            'Корзина: очистить мусор (нет папок)…', state=tk.DISABLED)
        return

    try:
        has_trash = tab.has_trash()
    except Exception:
        has_trash = False

    state = tk.NORMAL if has_trash else tk.DISABLED
    edit_menu.entryconfigure('Корзина: восстановить…', state=state)
    edit_menu.entryconfigure('Корзина: удалить окончательно…', state=state)
    edit_menu.entryconfigure('Корзина: очистить мусор (нет папок)…', state=state)


def run_archive_from_menu(gui):
    from ui.git.git_archive import run_archive
    run_archive(gui)


def run_full_archive_from_menu(gui):
    from ui.git.git_archive import run_full_archive
    run_full_archive(gui)
