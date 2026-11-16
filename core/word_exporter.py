# -*- coding: utf-8 -*-
"""Генерация документов Word (.docx) из текста."""

import os
import re

from docx import Document
from docx.enum.text import WD_BREAK, WD_COLOR_INDEX
from docx.shared import Pt, RGBColor

# Строки, которые считаются заголовками-разделителями для новой страницы
_HEADER_PATTERN = re.compile(r'^#\s*(={3,}|-{3,}|class\s+\w+|def\s+\w+)')

def export_to_docx(py_text: str, docx_path: str, title: str = "Код") -> bool:
    """Конвертирует текст Python-кода в документ Word.
    
    Разбивает на страницы:
    - по заголовкам-разделителям (комментарии вида # === или # class...)
    - или каждые 60 строк, если разделителей нет.
    
    Возвращает True при успехе, False при ошибке.
    """
    try:
        doc = Document()
        
        # Настраиваем базовый стиль (моноширинный шрифт для кода)
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Courier New'
        font.size = Pt(10)
        
        # Добавляем заголовок документа (по желанию)
        if title:
            heading = doc.add_heading(title, level=1)
            for run in heading.runs:
                run.font.name = 'Courier New'
        
        lines = py_text.split('\n')
        lines_on_current_page = 0
        PAGE_LIMIT = 60  # Максимум строк на страницу, если нет разделителей
        
        for i, line in enumerate(lines):
            # Проверяем, не нужно ли начать новую страницу
            if lines_on_current_page > 0:
                is_header = bool(_HEADER_PATTERN.match(line))
                if is_header or lines_on_current_page >= PAGE_LIMIT:
                    doc.add_page_break()
                    lines_on_current_page = 0
            
            # Добавляем строку в документ
            # Если строка пустая, добавляем пустой параграф (для отступа)
            if line.strip():
                p = doc.add_paragraph(line)
                # Делаем так, чтобы не было двойных отступов
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
            else:
                p = doc.add_paragraph("")
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                
            lines_on_current_page += 1

        # Сохраняем
        doc.save(docx_path)
        return True
        
    except Exception as e:
        print(f"[word_exporter] Ошибка генерации Word: {e}")
        return False