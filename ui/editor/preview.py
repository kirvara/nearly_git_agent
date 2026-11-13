# -*- coding: utf-8 -*-
"""РџСЂРµРІСЊСЋ С„Р°Р№Р»Р° (С‚РѕР»СЊРєРѕ С‡С‚РµРЅРёРµ + СЂРµРґР°РєС‚РёСЂРѕРІР°РЅРёРµ) РґР»СЏ РІСЃС‚СЂРѕРµРЅРЅРѕРіРѕ СЂРµРґР°РєС‚РѕСЂР°."""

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
# РљРѕРЅСЃС‚Р°РЅС‚С‹
# ---------------------------------------------------------------------------

PREVIEW_MAX_BYTES = 1024 * 1024      # 1 РњР‘
PREVIEW_MAX_LINES = 10_000
HIGHLIGHT_MAX_CHARS = 100_000        # РќРµ РїРѕРґСЃРІРµС‡РёРІР°С‚СЊ СЃР»РёС€РєРѕРј Р±РѕР»СЊС€РёРµ С„Р°Р№Р»С‹

# --- РќР°С€Рё РІРёР·СѓР°Р»СЊРЅС‹Рµ С‚РµРіРё ---
VISUAL_TAGS = ('fmt_bold', 'fmt_italic', 'fmt_h1', 'fmt_h2', 'fmt_h3', 'fmt_h4')

# --- Р”РѕРїСѓСЃС‚РёРјС‹Рµ СЂР°Р·РјРµСЂС‹ (pt) ---
SIZE_PTS = tuple(range(10, 19))
VISUAL_SIZE_TAGS = tuple(f'fmt_size_{s}' for s in SIZE_PTS)


# ---------------------------------------------------------------------------
# РљР»Р°СЃСЃ
# ---------------------------------------------------------------------------

class PreviewPanel:
    """РџР°РЅРµР»СЊ РїСЂРµРІСЊСЋ: РїРѕРєР°Р·С‹РІР°РµС‚ СЃРѕРґРµСЂР¶РёРјРѕРµ С„Р°Р№Р»Р° РёР»Рё С‚РµРєСЃС‚-РїРѕРґСЃРєР°Р·РєСѓ."""

    def __init__(self, parent, root, on_modified_change=None):
        self._root = root
        self._on_modified_change = on_modified_change
        self._original_text = ''
        self._editable = False

        # РњРµС‚Р°РґР°РЅРЅС‹Рµ РѕС‚РєСЂС‹С‚РѕРіРѕ С„Р°Р№Р»Р° (РґР»СЏ СЃРѕС…СЂР°РЅРµРЅРёСЏ).
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        
        # РљСЌС€ YAML front-matter (РµСЃР»Рё С„Р°Р№Р» РёР· Vault)
        self._yaml_meta = {}
        
        # Р¤Р»Р°Рі РёР·РјРµРЅРµРЅРёР№ РІ YAML (РІС‹СЃС‚Р°РІР»СЏРµС‚СЃСЏ С„РѕСЂРјРѕР№)
        self._form_dirty = False

        # Р¤Р»Р°Рі РІРёР·СѓР°Р»СЊРЅС‹С… РёР·РјРµРЅРµРЅРёР№
        self._visual_dirty = False

        # --- Р’РЅРµС€РЅРёР№ Frame ---
        self.frame = tk.Frame(parent, bg='#19232d')

        # --- Text ---
        self.text = tk.Text(
            self.frame,
            font=('Consolas', 10),
            wrap=tk.NONE,
            bg='#19232d',
            fg='#dfe1e2',
            insertbackground='white',
            padx=8, pady=8, bd=0,
            highlightthickness=0,
            state=tk.NORMAL,
            undo=True,
            autoseparators=True,
            maxundo=-1,
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # --- РЎРєСЂРѕР»Р» ---
        self.scroll_y = ttk.Scrollbar(self.frame, orient=tk.VERTICAL,
                                      command=self.text.yview)
        self.scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.config(yscrollcommand=self.scroll_y.set)

        # --- РќР°СЃС‚СЂРѕР№РєР° С‚РµРіРѕРІ (РІС‹РЅРµСЃРµРЅР° РІ РѕС‚РґРµР»СЊРЅС‹Р№ РјРѕРґСѓР»СЊ) ---
        from ui.editor.preview_tags import setup_tags
        setup_tags(self.text, SIZE_PTS)

        # --- РћС‚СЃР»РµР¶РёРІР°РЅРёРµ РёР·РјРµРЅРµРЅРёР№ С‚РµРіРѕРІ ---
        self.text.bind('<<Modified>>', self._on_text_modified)

        # --- РљРѕРїРёСЂРѕРІР°РЅРёРµ/РІС‹РґРµР»РµРЅРёРµ (Ctrl+C, Ctrl+V, Ctrl+A) ---
        attach_copy_select_bindings(self.text, root)

        # --- РљРѕРЅС‚РµРєСЃС‚РЅРѕРµ РјРµРЅСЋ (РїСЂР°РІС‹Р№ РєР»РёРє) ---
        attach_context_menu(
            self.text,
            root,
            readonly_check=lambda: not self._editable,
        )

        # --- РћС‚СЃР»РµР¶РёРІР°РЅРёРµ РёР·РјРµРЅРµРЅРёР№ (РґР»СЏ editable) ---
        self.text.bind('<KeyRelease>', self._on_text_changed)
        self.text.bind('<ButtonRelease-1>', self._on_text_changed)

        # РЎС‚Р°СЂС‚РѕРІРѕРµ СЃРѕСЃС‚РѕСЏРЅРёРµ вЂ” read-only.
        self._apply_readonly()

    # ------------------------------------------------------------------
    # РџСѓР±Р»РёС‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ: РІРёРґР¶РµС‚
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame РґР»СЏ СѓРїР°РєРѕРІРєРё РІ paned."""
        return self.frame

    # ------------------------------------------------------------------
    # РџСѓР±Р»РёС‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ: РјРµС‚Р°РґР°РЅРЅС‹Рµ С„Р°Р№Р»Р°
    # ------------------------------------------------------------------

    def get_full_path(self):
        return self._full_path

    def get_rel_path(self):
        return self._rel_path

    def get_encoding(self):
        return self._encoding
        
    def get_yaml_meta(self):
        """РџРѕР»СѓС‡РёС‚СЊ С‚РµРєСѓС‰РёР№ YAML front-matter (РµСЃР»Рё РµСЃС‚СЊ)."""
        return self._yaml_meta

    def mark_yaml_changed(self):
        """Р’С‹Р·С‹РІР°РµС‚СЃСЏ РёР· С„РѕСЂРјС‹ РїСЂРё РёР·РјРµРЅРµРЅРёРё РїРѕР»РµР№."""
        if self.get_full_path():
            self._form_dirty = True
            self._notify_modified()

    def mark_visual_changed(self):
        """Р’С‹Р·С‹РІР°РµС‚СЃСЏ РёР· editable.py РїРѕСЃР»Рµ РЅР°Р»РѕР¶РµРЅРёСЏ С‚РµРіРѕРІ."""
        self._visual_dirty = True
        self._notify_modified()

    # ------------------------------------------------------------------
    # РџСѓР±Р»РёС‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ: СЃРѕРґРµСЂР¶РёРјРѕРµ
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
            self.set_text(f'РќРµ СѓРґР°Р»РѕСЃСЊ РїРѕР»СѓС‡РёС‚СЊ СЂР°Р·РјРµСЂ С„Р°Р№Р»Р°:\n{e}\n', tag='warn')
            return

        if size > PREVIEW_MAX_BYTES:
            self.set_text(
                f'Р¤Р°Р№Р» СЃР»РёС€РєРѕРј Р±РѕР»СЊС€РѕР№ РґР»СЏ РїСЂРѕСЃРјРѕС‚СЂР°: {size / 1024 / 1024:.1f} РњР‘\n'
                f'Р›РёРјРёС‚: {PREVIEW_MAX_BYTES // 1024 // 1024} РњР‘.\n',
                tag='warn',
            )
            return

        try:
            with open(full_path, 'rb') as f:
                raw = f.read(PREVIEW_MAX_BYTES)
        except OSError as e:
            self.set_text(f'РќРµ СѓРґР°Р»РѕСЃСЊ РїСЂРѕС‡РёС‚Р°С‚СЊ С„Р°Р№Р»:\n{e}\n', tag='warn')
            return

        text, encoding = decode_bytes(raw)
        if text is None:
            self.set_text('РќРµ СѓРґР°Р»РѕСЃСЊ РѕРїСЂРµРґРµР»РёС‚СЊ РєРѕРґРёСЂРѕРІРєСѓ С„Р°Р№Р»Р°.\n', tag='warn')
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

        header = f'{rel_path}  [{encoding}, {size} Р±Р°Р№С‚]'
        if encoding == 'cp1251':
            header += '  (РјРѕР¶РµС‚ Р±С‹С‚СЊ РЅРµРІРµСЂРЅРѕ)'
        if truncated:
            header += f'  (РїРѕРєР°Р·Р°РЅС‹ РїРµСЂРІС‹Рµ {PREVIEW_MAX_LINES} СЃС‚СЂРѕРє)'

        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, header + '\n', 'path')
        self.text.insert(tk.END, 'в”Ђ' * 60 + '\n', 'dim')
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

        # РџРѕРґСЃРІРµС‚РєР° СЃРёРЅС‚Р°РєСЃРёСЃР° / Markdown
        self._apply_syntax_highlight()

    # ------------------------------------------------------------------
    # РџСѓР±Р»РёС‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ: СЂРµРґР°РєС‚РёСЂРѕРІР°РЅРёРµ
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
    # РџСѓР±Р»РёС‡РЅС‹Р№ РёРЅС‚РµСЂС„РµР№СЃ: СЃРѕС…СЂР°РЅРµРЅРёРµ
    # ------------------------------------------------------------------

    def save_to_disk(self):
        if not self._full_path:
            return False, 'Р¤Р°Р№Р» РЅРµ РѕС‚РєСЂС‹С‚'

        if self.has_visual_formatting():
            ans = messagebox.askyesno(
                'РћР±РЅР°СЂСѓР¶РµРЅРѕ С„РѕСЂРјР°С‚РёСЂРѕРІР°РЅРёРµ',
                'Р’ С‚РµРєСЃС‚Рµ РµСЃС‚СЊ С„РѕСЂРјР°С‚РёСЂРѕРІР°РЅРёРµ (Р¶РёСЂРЅС‹Р№, Р·Р°РіРѕР»РѕРІРєРё).\n\n'
                'РЎРѕС…СЂР°РЅРёС‚СЊ РµРіРѕ РІ С„РѕСЂРјР°С‚Рµ RTF?',
                parent=self._root
            )
            if ans:
                ok, err = self._save_as_rtf()
                if not ok and err != 'РЎРѕС…СЂР°РЅРµРЅРёРµ РѕС‚РјРµРЅРµРЅРѕ':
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
    # Р’РЅСѓС‚СЂРµРЅРЅРµРµ: СЂРµР¶РёРјС‹
    # ------------------------------------------------------------------

    def _apply_readonly(self):
        self.text.config(state=tk.NORMAL)
        self.text.bind('<Key>', lambda e: 'break')

    def _apply_editable(self):
        self.text.config(state=tk.NORMAL)
        self.text.unbind('<Key>')

    # ------------------------------------------------------------------
    # Р’РЅСѓС‚СЂРµРЅРЅРµРµ: РёР·РјРµРЅРµРЅРёСЏ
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
    # Р’РЅСѓС‚СЂРµРЅРЅРµРµ: РїРѕРґСЃРІРµС‚РєР°
    # ------------------------------------------------------------------

    def _apply_syntax_highlight(self):
        """РќР°РІРµСЃРёС‚СЊ С‚РµРіРё СЃРёРЅС‚Р°РєСЃРёСЃР° (Python РёР»Рё Markdown) РЅР° С‚РµРєСѓС‰РёР№ С‚РµРєСЃС‚."""
        if not self._full_path:
            return

        # РЈРґР°Р»РёС‚СЊ СЃС‚Р°СЂС‹Рµ С‚РµРіРё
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

        # РџРѕРёСЃРє РґРѕР»Р¶РµРЅ РѕСЃС‚Р°РІР°С‚СЊСЃСЏ РїРѕРІРµСЂС…
        self.text.tag_raise('find_current')
        self.text.tag_raise('find_all')

    # ------------------------------------------------------------------
    # Р’РЅСѓС‚СЂРµРЅРЅРµРµ: RTF
    # ------------------------------------------------------------------

    def has_visual_formatting(self):
        """РџСЂРѕРІРµСЂРёС‚СЊ, РµСЃС‚СЊ Р»Рё РІ С‚РµРєСЃС‚Рµ РІРёР·СѓР°Р»СЊРЅС‹Рµ С‚РµРіРё (РІРєР»СЋС‡Р°СЏ СЂР°Р·РјРµСЂС‹)."""
        for tag in VISUAL_TAGS + VISUAL_SIZE_TAGS:
            ranges = self.text.tag_ranges(tag)
            if ranges:
                return True
        return False

    def apply_size(self, start, end, pt):
        """РџСЂРёРјРµРЅРёС‚СЊ СЂР°Р·РјРµСЂ pt Рє РґРёР°РїР°Р·РѕРЅСѓ, СЃРЅСЏРІ РїСЂРµРґС‹РґСѓС‰РёР№ СЂР°Р·РјРµСЂ."""
        if pt not in SIZE_PTS:
            return
        for s in SIZE_PTS:
            self.text.tag_remove(f'fmt_size_{s}', start, end)
        self.text.tag_add(f'fmt_size_{pt}', start, end)
        self.mark_visual_changed()

    def _save_as_rtf(self):
        """РЎРѕР±СЂР°С‚СЊ С‚РµРіРё, Р·Р°РїСЂРѕСЃРёС‚СЊ РїСѓС‚СЊ Рё СЃРѕС…СЂР°РЅРёС‚СЊ РІ RTF."""
        from ui.editor.export.rtf import save_widget_as_rtf
        return save_widget_as_rtf(self)
