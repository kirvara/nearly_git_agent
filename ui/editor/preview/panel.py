"""Основной класс панели предпросмотра (PreviewPanel)."""

import os
import tkinter as tk
from tkinter import messagebox

from core.editor_io import write_text
from core.vault import merge_front_matter, split_front_matter
from ui.editor.coding import decode_bytes
from ui.editor.highlight import COLORS, highlight_python
from ui.editor.markdown_parser import (
    TAG_BOLD,
    TAG_CODE,
    TAG_H1,
    TAG_H2,
    TAG_H3,
    TAG_ITALIC,
    TAG_LIST,
    parse_markdown,
)
from ui.text_helpers import attach_context_menu, attach_copy_select_bindings

from .builders import build_editor_widgets
from .line_numbers import LineNumberMixin
from .ruler import RulerMixin
from .theme import SIZE_PTS, apply_theme

PREVIEW_MAX_BYTES = 1024 * 1024
PREVIEW_MAX_LINES = 10_000
HIGHLIGHT_MAX_CHARS = 100_000

VISUAL_TAGS = (
    'fmt_bold', 'fmt_italic', 'fmt_h1', 'fmt_h2', 'fmt_h3', 'fmt_h4',
)
VISUAL_SIZE_TAGS = tuple(f'fmt_size_{s}' for s in SIZE_PTS)


class PreviewPanel(LineNumberMixin, RulerMixin):
    """Панель превью: показывает содержимое файла или текст-подсказку."""

    def __init__(self, parent, root, on_modified_change=None):
        self._root = root
        self._on_modified_change = on_modified_change
        self._original_text = ''
        self._editable = False

        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        self._yaml_meta = {}
        self._form_dirty = False
        self._visual_dirty = False

        self.frame = tk.Frame(parent, bg='#19232d')

        # Получаем все виджеты, включая ruler_canvas
        (self.line_numbers, self.text,
         self.scroll_y, self.ruler_canvas) = build_editor_widgets(
             self.frame)

        self._init_ruler()
        apply_theme(self.text, self.line_numbers)

        # Привязываем прокрутку текста к Canvas
        def on_text_scroll(*args):
            self.scroll_y.set(*args)
            self._update_ruler()

        self.text.config(yscrollcommand=on_text_scroll)
        self.line_numbers.config(yscrollcommand=self.scroll_y.set)

        self.text.bind('<<Modified>>', self._on_text_modified)
        attach_copy_select_bindings(self.text, root)
        attach_context_menu(
            self.text, root,
            readonly_check=lambda: not self._editable)

        self.text.bind('<KeyRelease>', self._on_text_changed)
        self.text.bind('<ButtonRelease-1>', self._on_text_changed)

        # Обновление номеров строк
        self.text.bind('<KeyRelease>', self._update_line_numbers, add='+')
        self.text.bind('<MouseWheel>', self._update_line_numbers, add='+')
        self.text.bind('<Configure>', self._update_line_numbers, add='+')

        # Обновление вертикальной линии
        self.text.bind('<KeyRelease>', self._update_ruler, add='+')
        self.text.bind('<MouseWheel>', self._update_ruler, add='+')
        self.text.bind('<Configure>', self._update_ruler, add='+')

        self._apply_readonly()
        self._update_line_numbers()
        self._update_ruler()

    @property
    def widget(self):
        return self.frame

    def get_full_path(self):
        return self._full_path

    def get_rel_path(self):
        return self._rel_path

    def get_encoding(self):
        return self._encoding

    def get_yaml_meta(self):
        return self._yaml_meta

    def mark_yaml_changed(self):
        if self.get_full_path():
            self._form_dirty = True
            self._notify_modified()

    def mark_visual_changed(self):
        self._visual_dirty = True
        self._notify_modified()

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
        self._update_line_numbers()
        self._update_ruler()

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
        self._update_line_numbers()
        self._update_ruler()

    def get_content(self):
        return self.text.get('1.0', tk.END)

    def show_file(self, full_path, rel_path):
        try:
            size = os.path.getsize(full_path)
        except OSError as e:
            self.set_text(
                f'Не удалось получить размер файла:\n{e}\n', tag='warn')
            return

        if size > PREVIEW_MAX_BYTES:
            mb = size / 1024 / 1024
            self.set_text(
                f'Файл слишком большой: {mb:.1f} МБ\n', tag='warn')
            return

        try:
            with open(full_path, 'rb') as f:
                raw = f.read(PREVIEW_MAX_BYTES)
        except OSError as e:
            self.set_text(f'Не удалось прочитать файл:\n{e}\n', tag='warn')
            return

        text, encoding = decode_bytes(raw)
        if text is None:
            self.set_text('Не удалось определить кодировку файла.\n',
                          tag='warn')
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

        self._apply_syntax_highlight()
        self._update_line_numbers()
        self._update_ruler()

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
        if self._full_path is None:
            return False
        current = self._extract_body()
        return ((current != self._original_text)
                or self._form_dirty
                or self._visual_dirty)

    def can_undo(self):
        return self.is_modified()

    def undo(self):
        try:
            self.text.edit_undo()
        except tk.TclError:
            pass
        self._notify_modified()

    def reset_to_original(self):
        if self._full_path is None:
            return
        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, self._original_text)
        self._reset_undo()
        self._form_dirty = False
        self._visual_dirty = False
        self._apply_readonly()
        self._notify_modified()
        self._update_line_numbers()
        self._update_ruler()

    def save_to_disk(self):
        if not self._full_path:
            return False, 'Файл не открыт'

        if self.has_visual_formatting():
            ans = messagebox.askyesno(
                'Формат', 'Сохранить в RTF?', parent=self._root)
            if ans:
                ok, _ = self._save_as_rtf()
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
        self._update_line_numbers()
        self._update_ruler()

    def set_on_modified_change(self, callback):
        self._on_modified_change = callback

    def _apply_readonly(self):
        self.text.config(state=tk.NORMAL)
        self.text.bind('<Key>', lambda e: 'break')

    def _apply_editable(self):
        self.text.config(state=tk.NORMAL)
        self.text.unbind('<Key>')

    def _extract_body(self):
        """Точное тело файла из виджета (без шапки и разделителя).

        get('1.0', 'end-1c') возвращает содержимое в точности как
        вставлено — без служебного перевода строки, который Tk
        всегда добавляет в get('1.0', tk.END). rstrip не применяется:
        хвостовые переводы строк — часть содержимого, их изменение
        (добавление пустой строки в конец) должно делать файл «грязным».
        """
        content = self.text.get('1.0', 'end-1c')
        lines = content.split('\n')
        if lines and '[' in lines[0] and ']' in lines[0]:
            return '\n'.join(lines[2:])
        return content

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
            self._update_ruler()

    def _notify_modified(self):
        if self._on_modified_change:
            try:
                self._on_modified_change(self.is_modified())
            except Exception:
                pass

    def _apply_syntax_highlight(self):
        if not self._full_path:
            return

        for tag in COLORS:
            self.text.tag_remove(f'syntax_{tag}', '1.0', tk.END)
        fmt_tags = (TAG_H1, TAG_H2, TAG_H3, TAG_BOLD,
                    TAG_ITALIC, TAG_CODE, TAG_LIST)
        for tag in fmt_tags:
            self.text.tag_remove(tag, '1.0', tk.END)

        body = self.text.get('3.0', tk.END)
        if len(body) > HIGHLIGHT_MAX_CHARS:
            return

        if self._full_path.endswith('.py'):
            for (start, end, tag) in highlight_python(body):
                start_idx = self.text.index(f'3.0+{start}c')
                end_idx = self.text.index(f'3.0+{end}c')
                self.text.tag_add(f'syntax_{tag}', start_idx, end_idx)
        elif self._full_path.endswith('.md'):
            for (start, end, tag) in parse_markdown(body):
                start_idx = self.text.index(f'3.0+{start}c')
                end_idx = self.text.index(f'3.0+{end}c')
                self.text.tag_add(tag, start_idx, end_idx)

        self.text.tag_raise('find_current')
        self.text.tag_raise('find_all')

    def has_visual_formatting(self):
        for tag in VISUAL_TAGS + VISUAL_SIZE_TAGS:
            if self.text.tag_ranges(tag):
                return True
        return False

    def apply_size(self, start, end, pt):
        if pt not in SIZE_PTS:
            return
        for s in SIZE_PTS:
            self.text.tag_remove(f'fmt_size_{s}', start, end)
        self.text.tag_add(f'fmt_size_{pt}', start, end)
        self.mark_visual_changed()

    def _save_as_rtf(self):
        from ui.editor.export.rtf import save_rtf
        return save_rtf(self)