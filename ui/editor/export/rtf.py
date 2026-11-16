# -*- coding: utf-8 -*-
"""Сохранение текста с визуальным форматированием в RTF."""

import os
from tkinter import filedialog, messagebox

from core.rtf_saver import Paragraph, Span, save_rtf


def save_widget_as_rtf(panel):
    """Собрать теги виджета, запросить путь и сохранить в RTF.
    
    Возвращает (ok: bool, error: str | None).
    """
    initial_file = os.path.basename(panel._full_path)
    if initial_file.endswith('.txt') or initial_file.endswith('.im'):
        initial_file = initial_file.rsplit('.', 1)[0] + '.rtf'
        
    save_path = filedialog.asksaveasfilename(
        parent=panel._root,
        title='Сохранить как RTF',
        initialfile=initial_file,
        defaultextension='.rtf',
        filetypes=[('Rich Text Format', '*.rtf'), ('All files', '*.*')]
    )
    if not save_path:
        return False, 'Сохранение отменено'

    paragraphs = []
    body_text = panel.text.get('3.0', panel.text.tk.END)
    if not body_text:
        return False, 'Нет текста для сохранения'

    lines = body_text.split('\n')
    
    for line_idx, line_text in enumerate(lines):
        if not line_text:
            paragraphs.append(Paragraph(spans=(Span(text=''),)))
            continue
        
        line_num = line_idx + 3
        spans = []
        current_text = ""
        current_styles = None
        
        for col_idx in range(len(line_text) + 1):
            idx = f"{line_num}.{col_idx}"
            
            if col_idx < len(line_text):
                tags = panel.text.tag_names(idx)
                is_bold = 'fmt_bold' in tags
                is_italic = 'fmt_italic' in tags
                is_underline = False
                
                heading = 0
                if 'fmt_h1' in tags: heading = 1
                elif 'fmt_h2' in tags: heading = 2
                elif 'fmt_h3' in tags: heading = 3
                elif 'fmt_h4' in tags: heading = 4
                
                # --- размер шрифта ---
                size_pt = 0  # 0 = не задан, возьмётся DEFAULT_SIZE
                from ui.editor.preview import SIZE_PTS
                for s in SIZE_PTS:
                    if f'fmt_size_{s}' in tags:
                        size_pt = s
                        break
                
                style = (is_bold, is_italic, is_underline, heading, size_pt)
                char = line_text[col_idx]
            else:
                style = None
                char = None
            
            if style != current_styles or char is None:
                if current_text and current_styles is not None:
                    spans.append(Span(
                        text=current_text,
                        bold=current_styles[0],
                        italic=current_styles[1],
                        underline=current_styles[2],
                        heading=current_styles[3],
                        size=current_styles[4]
                    ))
                current_styles = style
                current_text = char if char is not None else ""
            else:
                current_text += char
        
        if spans:
            paragraphs.append(Paragraph(spans=tuple(spans)))
        else:
            paragraphs.append(Paragraph(spans=(Span(text=''),)))

    try:
        save_rtf(save_path, paragraphs)
        messagebox.showinfo('Готово', f'Файл успешно сохранён:\n{save_path}', parent=panel._root)
        return True, None
    except Exception as e:
        return False, f'Ошибка при сохранении RTF: {e}'