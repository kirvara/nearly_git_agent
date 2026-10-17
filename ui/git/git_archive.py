# -*- coding: utf-8 -*-
"""Архивация во вкладке «Git».

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).
Добавлен полный архив (2026-10-17).
Вывод путей к архивам (2026-10-17).

Что здесь:
- run_archive(gui)            — «Архив»: delta-архив в фоне
  (раньше — _do_archive);
- on_archive_result(gui, result, error) — показать результат delta
  (раньше — _on_archive_result);
- run_full_archive(gui)       — «📦 Полный архив»: полный архив в фоне;
- on_full_archive_result(gui, result, error) — показать результат full.

Пути к созданным архивам выводятся в область вывода (dim-цвет),
чтобы не искать файл по диску.

Зависимости:
- clear_git_output — из ui.git.git_output;
- start_spinner, stop_spinner — из ui.spinner;
- core.archive_flow, core.files — внутри функций.
"""

import threading
import tkinter as tk
from tkinter import messagebox

from ui.spinner import start_spinner, stop_spinner
from ui.git.git_output import clear_git_output


# ---------------------------------------------------------------------------
# Delta-архив
# ---------------------------------------------------------------------------

def run_archive(gui):
    """Создать delta-архив в фоне (раньше — _do_archive)."""
    from core.archive_flow import run_archive_flow, ArchiveReason
    from core.files import get_changed_files

    project_root = gui.agent.cwd or ''
    settings_snapshot = dict(gui.settings_data)

    gui.git_archive_btn.config(state=tk.DISABLED, text='⏳ Архив...')
    start_spinner(gui.git_status, 'Архивация', color='#27ae60')

    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Архивация изменённых файлов...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                files = get_changed_files(project_root)
                result = run_archive_flow(
                    project_root,
                    files,
                    ArchiveReason.MANUAL,
                    settings_snapshot,
                )
            except Exception as e:
                result = None
                error = str(e)
            else:
                error = None
        gui.root.after(0, on_archive_result, gui, result, error)

    threading.Thread(target=worker, daemon=True).start()


def on_archive_result(gui, result, error):
    """Показать результат delta-архивации (раньше — _on_archive_result)."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if error is not None:
        out.insert(tk.END, f'ОШИБКА архивации: {error}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result is None:
        out.insert(tk.END, 'Архивация не выполнена.\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'empty':
        out.insert(tk.END, 'Изменений нет — архивировать нечего.\n', 'dim')
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')
    elif result.stage == 'pc':
        out.insert(tk.END, 'Ошибка создания архива:\n', 'fail')
        out.insert(tk.END, str(result.pc_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'cloud':
        out.insert(tk.END, 'Архив создан на диске.\n', 'ok')
        if result.archive_path:
            out.insert(tk.END, f'  {result.archive_path}\n', 'dim')
        out.insert(tk.END, 'Облако недоступно:\n', 'fail')
        out.insert(tk.END, str(result.cloud_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Частично', color='#f39c12')
    elif result.stage == 'done':
        out.insert(tk.END, 'Архив создан и скопирован в облако.\n', 'ok')
        if result.archive_path:
            out.insert(tk.END, f'  {result.archive_path}\n', 'dim')
        if result.cloud_path:
            out.insert(tk.END, f'  {result.cloud_path}\n', 'dim')
        stop_spinner(gui.git_status, text='OK', color='#2ecc71')
    else:
        out.insert(tk.END, f'Неизвестный результат: {result.stage}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')


# ---------------------------------------------------------------------------
# Полный архив
# ---------------------------------------------------------------------------

def run_full_archive(gui):
    """Создать полный архив проекта в фоне.

    Перед запуском — подтверждение: полный архив обходит всё дерево
    и может быть большим. Отмена — выходим без действий.
    """
    if not messagebox.askyesno(
        'Полный архив',
        'Создать полный архив проекта?\n\n'
        'Архивируется всё дерево (кроме служебных папок: .git, '
        'archives, __pycache__, venv и т.п.).\n'
        'Может занять время и места на диске.',
    ):
        return

    from core.archive_flow import do_full_archive_once, ArchiveReason

    project_root = gui.agent.cwd or ''
    settings_snapshot = dict(gui.settings_data)

    gui.git_archive_btn.config(state=tk.DISABLED, text='⏳ Архив...')
    if hasattr(gui, 'git_full_archive_btn'):
        gui.git_full_archive_btn.config(state=tk.DISABLED, text='⏳ Полный...')
    start_spinner(gui.git_status, 'Полный архив', color='#27ae60')

    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Создание полного архива проекта...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                result = do_full_archive_once(
                    project_root,
                    settings_snapshot,
                    ArchiveReason.MANUAL,
                )
            except Exception as e:
                result = None
                error = str(e)
            else:
                error = None
        gui.root.after(0, on_full_archive_result, gui, result, error)

    threading.Thread(target=worker, daemon=True).start()


def on_full_archive_result(gui, result, error):
    """Показать результат полного архива."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if error is not None:
        out.insert(tk.END, f'ОШИБКА полного архива: {error}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result is None:
        out.insert(tk.END, 'Полный архив не создан.\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'pc':
        out.insert(tk.END, 'Ошибка создания полного архива:\n', 'fail')
        out.insert(tk.END, str(result.pc_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'cloud':
        out.insert(tk.END, 'Полный архив создан на диске.\n', 'ok')
        if result.archive_path:
            out.insert(tk.END, f'  {result.archive_path}\n', 'dim')
        out.insert(tk.END, 'Облако недоступно:\n', 'fail')
        out.insert(tk.END, str(result.cloud_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Частично', color='#f39c12')
    elif result.stage == 'done':
        out.insert(tk.END, 'Полный архив создан и скопирован в облако.\n', 'ok')
        if result.archive_path:
            out.insert(tk.END, f'  {result.archive_path}\n', 'dim')
        if result.cloud_path:
            out.insert(tk.END, f'  {result.cloud_path}\n', 'dim')
        stop_spinner(gui.git_status, text='OK', color='#2ecc71')
    else:
        out.insert(tk.END, f'Неизвестный результат: {result.stage}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')
    if hasattr(gui, 'git_full_archive_btn'):
        gui.git_full_archive_btn.config(state=tk.NORMAL, text='📦 Полный архив')