# -*- coding: utf-8 -*-
"""Превью файла (только чтение + редактирование) для встроенного редактора."""

import os
import tkinter as tk
from tkinter import ttk, messagebox

from core.editor_io import write_text
from ui.editor.coding import decode_bytes
from ui.editor.highlight import highlight_python, COLORS
from ui.editor.markdown_parser import (
    parse_markdown, TAG_H1, TAG_H2, TAG_H3, TAG_BOLD, TAG_ITALIC, TAG_CODE, TAG_LIST
)
from ui.text_helpers import attach_context_menu, attach_copy_select_bindings
from core.vault import split_front_matter, merge_front_matter


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

PREVIEW_MAX_BYTES = 1024 * 1024      # 1 МБ
PREVIEW_MAX_LINES = 10_000
HIGHLIGHT_MAX_CHARS = 100_000        # Не подсвечивать слишком большие файлы

# --- Наши визуальные теги ---
VISUAL_TAGS = ('fmt_bold', 'fmt_italic', 'fmt_h1', 'fmt_h2', 'fmt_h3', 'fmt_h4')

# --- Допустимые размеры (pt) ---
SIZE_PTS = tuple(range(10, 19))
VISUAL_SIZE_TAGS = tuple(f'fmt_size_{s}' for s in SIZE_PTS)


# ---------------------------------------------------------------------------
# Класс
# ---------------------------------------------------------------------------

class PreviewPanel:
    """Панель превью: показывает содержимое файла или текст-подсказку."""

    def __init__(self, parent, root, on_modified_change=None):
        self._root = root
        self._on_modified_change = on_modified_change
        self._original_text = ''
        self._editable = False

        # Метаданные открытого файла (для сохранения).
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        
        # Кэш YAML front-matter (если файл из Vault)
        self._yaml_meta = {}
        
        # Флаг изменений в YAML (выставляется формой)
        self._form_dirty = False

        # Флаг визуальных изменений
        self._visual_dirty = False

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Text ---
        self.text = tk.Text(
            self.frame,
            font=('Consolas', 10),
            wrap=tk.NONE,
            bg='#2c3e50',
            fg='#ecf0f1',
            insertbackground='white',
            padx=8, pady=8, bd=0,
            highlightthickness=0,
            state=tk.NORMAL,
            undo=True,
            autoseparators=True,
            maxundo=-1,
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # --- Скролл ---
        self.scroll_y = ttk.Scrollbar(self.frame, orient=tk.VERTICAL,
                                      command=self.text.yview)
        self.scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.config(yscrollcommand=self.scroll_y.set)

        # --- Настройка тегов (вынесена в отдельный модуль) ---
        from ui.editor.preview_tags import setup_tags
        setup_tags(self.text, SIZE_PTS)

        # --- Отслеживание изменений тегов ---
        self.text.bind('<<Modified>>', self._on_text_modified)

        # --- Копирование/выделение (Ctrl+C, Ctrl+V, Ctrl+A) ---
        attach_copy_select_bindings(self.text, root)

        # --- Контекстное меню (правый клик) ---
        attach_context_menu(
            self.text,
            root,
            readonly_check=lambda: not self._editable,
        )

        # --- Отслеживание изменений (для editable) ---
        self.text.bind('<KeyRelease>', self._on_text_changed)
        self.text.bind('<ButtonRelease-1>', self._on_text_changed)

        # Стартовое состояние — read-only.
        self._apply_readonly()

    # ------------------------------------------------------------------
    # Публичный интерфейс: виджет
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки в paned."""
        return self.frame

    # ------------------------------------------------------------------
    # Публичный интерфейс: метаданные файла
    # ------------------------------------------------------------------

    def get_full_path(self):
        return self._full_path

    def get_rel_path(self):
        return self._rel_path

    def get_encoding(self):
        return self._encoding
        
    def get_yaml_meta(self):
        """Получить текущий YAML front-matter (если есть)."""
        return self._yaml_meta

    def mark_yaml_changed(self):
        """Вызывается из формы при изменении полей."""
        if self.get_full_path():
            self._form_dirty = True
            self._notify_modified()

    def mark_visual_changed(self):
        """Вызывается из editable.py после наложения тегов."""
        self._visual_dirty = True
        self._notify_modified()

    # ------------------------------------------------------------------
    # Публичный интерфейс: содержимое
    # ------------------------------------------------------------------

    def clear(self):
        self.text.delete('1.0', tk.END)
        self._original_text = ''
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        self._yaml_meta = {}
        self._form_dirty = False
        self._visual_dirty = False
        self._apply_readonly()

    def set_text(self, text, tag=None):
        self.text.delete('1.0', tk.END)
        if tag:
            self.text.insert(tk.END, text, tag)
        else:
            self.text.insert(tk.END, text)
        self._original_text = self.get_content().rstrip('\n')
        self._full_path = None
        self._rel_path = ''
        self._yaml_meta = {}
        self._form_dirty = False
        self._visual_dirty = False
        self._apply_readonly()

    def get_content(self):
        return self.text.get('1.0', tk.END)

    def show_file(self, full_path, rel_path):
        try:
            size = os.path.getsize(full_path)
        except OSError as e:
            self.set_text(f'Не удалось получить размер файла:\n{e}\n', tag='warn')
            return

        if size > PREVIEW_MAX_BYTES:
            self.set_text(
                f'Файл слишком большой для просмотра: {size / 1024 / 1024:.1f} МБ\n'
                f'Лимит: {PREVIEW_MAX_BYTES // 1024 // 1024} МБ.\n',
                tag='warn',
            )
            return

        try:
            with open(full_path, 'rb') as f:
                raw = f.read(PREVIEW_MAX_BYTES)
        except OSError as e:
            self.set_text(f'Не удалось прочитать файл:\n{e}\n', tag='warn')
            return

        text, encoding = decode_bytes(raw)
        if text is None:
            self.set_text('Не удалось определить кодировку файла.\n', tag='warn')
            return

        self._yaml_meta = {}
        body_text = text
        if full_path.endswith('.md'):
            meta, body_text = split_front_matter(text)
            if meta:
                self._yaml_meta = meta

        lines = body_text.splitlines()
        truncated = False
        if len(lines) > PREVIEW_MAX_LINES:
            lines = lines[:PREVIEW_MAX_LINES]
            truncated = True

        body = '\n'.join(lines)

        header = f'{rel_path}  [{encoding}, {size} байт]'
        if encoding == 'cp1251':
            header += '  (может быть неверно)'
        if truncated:
            header += f'  (показаны первые {PREVIEW_MAX_LINES} строк)'

        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, header + '\n', 'path')
        self.text.insert(tk.END, '─' * 60 + '\n', 'dim')
        self.text.insert(tk.END, body)
        self.text.see('1.0')

        self._original_text = body
        self._reset_undo()
        self._apply_readonly()

        self._full_path = full_path
        self._rel_path = rel_path
        self._encoding = encoding or 'utf-8'
        self._form_dirty = False
        self._visual_dirty = False

        # Подсветка синтаксиса / Markdown
        self._apply_syntax_highlight()

    # ------------------------------------------------------------------
    # Публичный интерфейс: редактирование
    # ------------------------------------------------------------------

    def set_editable(self, editable):
        self._editable = bool(editable)
        if self._editable:
            self._apply_editable()
        else:
            self._apply_readonly()
        self._notify_modified()

    def is_editable(self):
        return self._editable

    def is_modified(self):
        if not self._original_text:
            return False
        current = self._extract_body()
        text_changed = (current != self._original_text)
        return text_changed or self._form_dirty or self._visual_dirty

    def can_undo(self):
        return self.is_modified()

    def undo(self):
        try:
            self.text.edit_undo()
        except tk.TclError:
            pass
        self._notify_modified()

    def reset_to_original(self):
        if not self._original_text:
            return
        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, self._original_text)
        self._reset_undo()
        self._form_dirty = False
        self._visual_dirty = False
        if self._editable:
            self._apply_editable()
        else:
            self._apply_readonly()
        self._notify_modified()

    # ------------------------------------------------------------------
    # Публичный интерфейс: сохранение
    # ------------------------------------------------------------------

    def save_to_disk(self):
        if not self._full_path:
            return False, 'Файл не открыт'

        if self.has_visual_formatting():
            ans = messagebox.askyesno(
                'Обнаружено форматирование',
                'В тексте есть форматирование (жирный, заголовки).\n\n'
                'Сохранить его в формате RTF?',
                parent=self._root
            )
            if ans:
                ok, err = self._save_as_rtf()
                if not ok and err != 'Сохранение отменено':
                    return False, err
                if ok:
                    self._visual_dirty = False 
                    self._original_text = self._extract_body()
                    self._reset_undo()
                    self._form_dirty = False
                    self._notify_modified()
                return True, None
            
        text = self._extract_body()

        if self._yaml_meta:
            final_text = merge_front_matter(self._yaml_meta, text)
        else:
            final_text = text

        ok, error = write_text(self._full_path, final_text, self._encoding)
        if not ok:
            return False, error

        self._original_text = text
        self._reset_undo()
        self._form_dirty = False
        self._visual_dirty = False
        self._notify_modified()
        return True, None

    def close_file(self):
        self.text.delete('1.0', tk.END)
        self._original_text = ''
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        self._yaml_meta = {}
        self._form_dirty = False
        self._visual_dirty = False
        self._editable = False
        self._apply_readonly()
        self._notify_modified()

    def set_on_modified_change(self, callback):
        self._on_modified_change = callback

    # ------------------------------------------------------------------
    # Внутреннее: режимы
    # ------------------------------------------------------------------

    def _apply_readonly(self):
        self.text.config(state=tk.NORMAL)
        self.text.bind('<Key>', lambda e: 'break')

    def _apply_editable(self):
        self.text.config(state=tk.NORMAL)
        self.text.unbind('<Key>')

    # ------------------------------------------------------------------
    # Внутреннее: изменения
    # ------------------------------------------------------------------

    def _extract_body(self):
        content = self.text.get('1.0', tk.END)
        lines = content.split('\n')
        if lines and '[' in lines[0] and ']' in lines[0]:
            return '\n'.join(lines[2:]).rstrip('\n')
        return content.rstrip('\n')

    def _reset_undo(self):
        try:
            self.text.edit_reset()
            self.text.edit_modified(False)
        except tk.TclError:
            pass

    def _on_text_changed(self, event=None):
        if not self._editable:
            return
        self._notify_modified()
        self._apply_syntax_highlight()
        
    def _on_text_modified(self, event=None):
        if self.text.edit_modified():
            self._notify_modified()
            self.text.edit_modified(False)

    def _notify_modified(self):
        if self._on_modified_change:
            try:
                self._on_modified_change(self.is_modified())
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Внутреннее: подсветка
    # ------------------------------------------------------------------

    def _apply_syntax_highlight(self):
        """Навесить теги синтаксиса (Python или Markdown) на текущий текст."""
        if not self._full_path:
            return

        # Удалить старые теги
        for tag in COLORS:
            self.text.tag_remove(f'syntax_{tag}', '1.0', tk.END)
        
        for tag in [TAG_H1, TAG_H2, TAG_H3, TAG_BOLD, TAG_ITALIC, TAG_CODE, TAG_LIST]:
            self.text.tag_remove(tag, '1.0', tk.END)

        body = self.text.get('3.0', tk.END)
        if len(body) > HIGHLIGHT_MAX_CHARS:
            return

        # --- Python ---
        if self._full_path.endswith('.py'):
            spans = highlight_python(body)
            for (start, end, tag) in spans:
                start_idx = self.text.index(f'3.0+{start}c')
                end_idx = self.text.index(f'3.0+{end}c')
                self.text.tag_add(f'syntax_{tag}', start_idx, end_idx)
        
        # --- Markdown ---
        elif self._full_path.endswith('.md'):
            spans = parse_markdown(body)
            for (start, end, tag) in spans:
                start_idx = self.text.index(f'3.0+{start}c')
                end_idx = self.text.index(f'3.0+{end}c')
                self.text.tag_add(tag, start_idx, end_idx)

        # Поиск должен оставаться поверх
        self.text.tag_raise('find_current')
        self.text.tag_raise('find_all')

    # ------------------------------------------------------------------
    # Внутреннее: RTF
    # ------------------------------------------------------------------

    def has_visual_formatting(self):
        """Проверить, есть ли в тексте визуальные теги (включая размеры)."""
        for tag in VISUAL_TAGS + VISUAL_SIZE_TAGS:
            ranges = self.text.tag_ranges(tag)
            if ranges:
                return True
        return False

    def apply_size(self, start, end, pt):
        """Применить размер pt к диапазону, сняв предыдущий размер."""
        if pt not in SIZE_PTS:
            return
        for s in SIZE_PTS:
            self.text.tag_remove(f'fmt_size_{s}', start, end)
        self.text.tag_add(f'fmt_size_{pt}', start, end)
        self.mark_visual_changed()

    def _save_as_rtf(self):
        """Собрать теги, запросить путь и сохранить в RTF."""
        from ui.editor.export.rtf import save_widget_as_rtf
        return save_widget_as_rtf(self)