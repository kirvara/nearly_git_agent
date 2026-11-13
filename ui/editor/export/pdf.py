# -*- coding: utf-8 -*-
"""Экспорт текущего файла редактора в PDF (.pdf).

Схема: текст → временный .docx → LibreOffice headless → .pdf.
"""

import os
import tempfile
from tkinter import filedialog, messagebox

from core.word_exporter import export_to_docx
from core.pdf_exporter import export_docx_to_pdf

from ui.editor.export.word import _ensure_exportable


def run_export_to_pdf(controller):
    """Диалог + экспорт в PDF. Вызывается из EditableController.export_to_pdf."""
    prepared = _ensure_exportable(controller)
    if prepared is None:
        return
    full_path, text = prepared

    base_name = os.path.splitext(os.path.basename(full_path))[0] + '.pdf'
    initial_dir = os.path.dirname(full_path)

    save_path = filedialog.asksaveasfilename(
        parent=controller._gui.root,
        title='Экспорт в PDF',
        initialdir=initial_dir,
        initialfile=base_name,
        defaultextension='.pdf',
        filetypes=[('PDF документ', '*.pdf'), ('Все файлы', '*.*')],
    )
    if not save_path:
        return

    controller._status.show_text('Генерация PDF...')
    controller._gui.root.update_idletasks()

    # 1. Создаём временный DOCX
    fd, tmp_docx = tempfile.mkstemp(suffix='.docx')
    os.close(fd)

    try:
        title = os.path.basename(full_path)

        # 2. Сохраняем текст во временный DOCX
        success = export_to_docx(text, tmp_docx, title=title)
        if not success:
            raise Exception('Не удалось создать временный Word-файл.')

        # 3. Конвертируем DOCX → PDF
        ok, msg = export_docx_to_pdf(tmp_docx, save_path)

        if ok:
            controller._status.show_text('Экспорт в PDF завершен')
            messagebox.showinfo(
                'Готово',
                f'Файл успешно сохранён:\n{save_path}',
                parent=controller._gui.root,
            )
        else:
            controller._status.show_error('Ошибка экспорта')
            messagebox.showerror('Ошибка PDF', msg, parent=controller._gui.root)

    except Exception as e:
        controller._status.show_error('Ошибка экспорта')
        messagebox.showerror(
            'Ошибка',
            f'Не удалось создать PDF:\n{e}',
            parent=controller._gui.root,
        )

    finally:
        # 4. Удаляем временный файл в любом случае
        if os.path.exists(tmp_docx):
            try:
                os.remove(tmp_docx)
            except Exception:
                pass