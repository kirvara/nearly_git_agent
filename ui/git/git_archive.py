# -*- coding: utf-8 -*-
"""Логика архивации для меню «Архивация».

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).
Кнопки из вкладки Git перенесены в главное меню «Архивация» (2026-10-19).

Что здесь:
- run_archive(gui)        — создать delta-архив;
- on_archive_result(...)  — показать результат delta (done);
- on_archive_blocked(...) — показать ошибки синтаксиса (stage='syntax');
- show_syntax_block(...)  — единая точка показа окна ошибок;
- show_pc_cloud_error(...) — единая точка показа ошибок pc/cloud;
- run_full_archive(gui)   — создать полный архив;
- on_full_archive_result  — показать результат full;
- _show_archive_result_dialog(...) — кастомное окно с путями и копированием.

Логика архивации — в core.archive_flow (do_archive_once /
do_full_archive_once) и core.archive / core.archive_full.
"""

import tkinter as tk
from tkinter import messagebox

# ---------------------------------------------------------------------------
# Delta-архив
# ---------------------------------------------------------------------------

def run_archive(gui):
    """Создать delta-архив изменённых файлов (в фоне)."""
    from ui.spinner import start_spinner

    start_spinner(gui.git_status, 'Архив', color='#27ae60')

    import os
    import threading

    from core.archive import ArchiveReason
    from core.archive_flow import do_archive_once

    project_root = gui.agent.cwd or os.getcwd()
    settings_snapshot = dict(gui.settings_data)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                result = do_archive_once(
                    project_root,
                    settings_snapshot,
                    ArchiveReason.MANUAL,
                )
            except Exception as e:
                gui.root.after(0, on_archive_error, gui, f'flow: {e}', None)
                return

        if result.stage == 'empty':
            gui.root.after(0, on_archive_empty, gui)
            return

        if result.stage == 'syntax':
            gui.root.after(0, on_archive_blocked, gui, result)
            return

        if result.stage in ('pc', 'cloud'):
            gui.root.after(0, show_pc_cloud_error, gui, result)
            return

        gui.root.after(0, on_archive_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def on_archive_empty(gui):
    """Изменений нет — архивировать нечего."""
    from ui.spinner import stop_spinner
    stop_spinner(gui.git_status, text='Нечего архивировать', color='#95a5a6')

    # Сообщаем пользователю через messagebox, так как вкладка Git не используется
    messagebox.showinfo('Архивация', 'Изменений нет — архивировать нечего.', parent=gui.root)


def on_archive_error(gui, message, result):
    """Ошибка архивации."""
    from ui.spinner import stop_spinner
    stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    messagebox.showerror('Ошибка архивации', message, parent=gui.root)


def on_archive_blocked(gui, result):
    """Барьер синтаксиса не пройден — показать окно ошибок."""
    from ui.spinner import stop_spinner
    stop_spinner(gui.git_status, text='Барьер', color='#e67e22')

    show_syntax_block(gui, result)


def on_archive_result(gui, result):
    """Показать результат delta-архивации (stage='done')."""
    from ui.spinner import stop_spinner

    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')

    _show_archive_result_dialog(
        gui, "Delta-архив", result.archive_path, result.cloud_path,
    )


def show_syntax_block(gui, result):
    """Показать окно ошибок синтаксиса (stage='syntax').

    Единая точка для ручного дельта и таймера — чтобы формат
    и текст не разъезжались.
    """
    from ui.widgets.error_list_dialog import (
        INTRO_ARCHIVE_SYNTAX,
        show_error_list,
    )
    from ui.widgets.error_list_format import format_issues_for_dialog

    project_root = gui.agent.cwd or ''
    lines = format_issues_for_dialog(result.issues or [], project_root)
    show_error_list(
        gui.root,
        'Архив не создан',
        INTRO_ARCHIVE_SYNTAX,
        lines,
    )


def show_pc_cloud_error(gui, result):
    """Показать окно с сообщением об ошибке pc/cloud (P2).

    pc    — архив не создан (ошибка ОС);
    cloud — архив на диске есть, но облако упало.
    """
    from ui.widgets.error_list_dialog import show_error_list

    if result.stage == 'pc':
        title = 'Архив не создан'
        intro = (
            'Создание архива в данный момент невозможно: '
            f'{result.pc_message or "неизвестная ошибка"}.'
        )
        lines = []
    else:  # cloud
        title = 'Облако недоступно'
        intro = (
            'Архив на диске создан, но не скопирован в облако: '
            f'{result.cloud_message or "неизвестная ошибка"}.'
        )
        lines = [f'• {result.archive_path}'] if result.archive_path else []

    show_error_list(gui.root, title, intro, lines)


# ---------------------------------------------------------------------------
# Полный архив
# ---------------------------------------------------------------------------

def run_full_archive(gui):
    """Создать полный архив проекта (в фоне)."""
    from ui.spinner import start_spinner

    start_spinner(gui.git_status, 'Полный архив', color='#16a085')

    import os
    import threading

    from core.archive_flow import do_full_archive_once

    project_root = gui.agent.cwd or os.getcwd()
    settings_snapshot = dict(gui.settings_data)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                result = do_full_archive_once(
                    project_root,
                    settings_snapshot,
                )
            except Exception as e:
                gui.root.after(0, on_archive_error, gui, f'flow: {e}', None)
                return

        gui.root.after(0, on_full_archive_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def on_full_archive_result(gui, result):
    """Показать результат полного архива (только в кастомном окне)."""
    from ui.spinner import stop_spinner

    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')

    # Всплывающее окно (с возможностью копирования)
    _show_archive_result_dialog(gui, "Полный архив", result.archive_path, result.cloud_path)


def _show_archive_result_dialog(gui, title, local_path, cloud_path):
    """Показать кастомное окно с путями к архиву (с нативным копированием)."""
    from ui.text_helpers import attach_context_menu, attach_copy_select_bindings

    win = tk.Toplevel(gui.root)
    win.title(title)
    win.geometry("620x220")
    win.transient(gui.root)
    win.grab_set()
    win.configure(bg='#ecf0f1')

    def _make_path_widget(parent, label_text, path_str):
        tk.Label(
            parent, text=label_text, font=('Segoe UI', 10, 'bold'),
            bg='#ecf0f1', fg='#2c3e50'
        ).pack(anchor='w', padx=10, pady=(10, 2))

        # Используем tk.Text (в одну строку) вместо tk.Entry
        text_box = tk.Text(
            parent, height=1, width=80, font=('Consolas', 10),
            bg='white', fg='#2c3e50', bd=1, relief=tk.SOLID, padx=5, pady=3,
            highlightthickness=0
        )
        text_box.insert('1.0', str(path_str) if path_str else '—')
        text_box.pack(padx=10, fill=tk.X)

        # Блокируем ввод, но разрешаем выделение мышкой
        text_box.bind('<Key>', lambda e: 'break')

        # Подключаем наши хелперы (контекстное меню и Ctrl+C/V/A)
        attach_copy_select_bindings(text_box, gui.root)
        attach_context_menu(text_box, gui.root)

        return text_box

    _make_path_widget(win, "Локальный архив:", local_path)
    if cloud_path:
        _make_path_widget(win, "Копия в облаке:", cloud_path)

    tk.Button(
        win, text="Закрыть", command=win.destroy,
        bg='#3498db', fg='white', bd=0, padx=20, pady=5, cursor='hand2'
    ).pack(pady=20)

    # Автоматически копируем локальный путь в буфер при открытии
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(str(local_path))
    except Exception:
        pass