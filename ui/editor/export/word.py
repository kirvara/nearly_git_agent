# -*- coding: utf-8 -*-
"""
Created on Wed Nov 11 09:11:35 2026

"""
# -*- coding: utf-8 -*-
"""Экспорт текущего файла редактора в Word (.docx)."""

import os
from tkinter import filedialog, messagebox

from core.word_exporter import export_to_docx


def _ensure_exportable(controller):
    """Проверить, что есть открытый непустой файл.

    Возвращает (full_path, text) или None, если экспорт невозможен.
    Побочный эффект: пишет в status/messagebox при отказе.
    """
    full_path = controller._panel.get_full_path()
    if not full_path:
        controller._status.show_text('Нет открытого файла для экспорта')
        return None

    text = controller._panel._extract_body()
    if not text.strip():
        messagebox.showwarning('Экспорт', 'Файл пуст', parent=controller._gui.root)
        return None

    return full_path, text


def run_export_to_word(controller):
    """Диалог + экспорт в Word. Вызывается из EditableController.export_to_word."""
    prepared = _ensure_exportable(controller)
    if prepared is None:
        return
    full_path, text = prepared

    base_name = os.path.splitext(os.path.basename(full_path))[0] + '.docx'
    initial_dir = os.path.dirname(full_path)

    save_path = filedialog.asksaveasfilename(
        parent=controller._gui.root,
        title='Экспорт в Word',
        initialdir=initial_dir,
        initialfile=base_name,
        defaultextension='.docx',
        filetypes=[('Документ Word', '*.docx'), ('Все файлы', '*.*')],
    )
    if not save_path:
        return

    controller._status.show_text('Генерация Word документа...')
    controller._gui.root.update_idletasks()

    title = os.path.basename(full_path)
    success = export_to_docx(text, save_path, title=title)

    if success:
        controller._status.show_text('Экспорт в Word завершен')
        messagebox.showinfo(
            'Готово',
            f'Файл успешно сохранён:\n{save_path}',
            parent=controller._gui.root,
        )
    else:
        controller._status.show_error('Ошибка экспорта')
        messagebox.showerror(
            'Ошибка',
            'Не удалось создать документ Word.',
            parent=controller._gui.root,
        )
