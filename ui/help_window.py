"""Окно справки NearlyGitAgent: рендер Markdown из docs/help."""

import os
import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox
import textwrap

_DOCS_HELP_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'docs', 'help',
)

_GAP_CHARS = 2          # распорка между колонками таблицы, в символах
_MIN_WRAP = 40          # минимальная ширина переноса обычного текста
_DEFAULT_WRAP = 80      # ширина переноса, пока окно ещё не отображено

_LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
_INDEX_FILE = 'index.md'


def _visual_len(cell):
    """Длина видимого текста ячейки: метка ссылки вместо полной разметки."""
    return len(_LINK_RE.sub(r'\1', cell))


class HelpWindow:
    """Единственное окно справки с навигацией «Назад»/«Содержание»."""

    _instance = None

    def __init__(self, master):
        self._master = master
        self._win = None
        self._text = None
        self._history = []
        self._current = None
        self._link_seq = 0
        self._last_width = 0

    # ---------------- публичный вход ----------------

    @classmethod
    def open_section(cls, master, filename):
        win = cls._instance
        if win is None or win._win is None or not tk.winfo_exists(win._win):
            win = cls(master)
            cls._instance = win
            win._build()
        win._show(filename)
        return win._win

    # ---------------- построение окна ----------------

    def _build(self):
        self._win = tk.Toplevel(self._master)
        self._win.title('Справка NearlyGitAgent')
        self._win.geometry('900x560')

        # Горизонтальный скроллбар пакуется первым — тянется на всю ширину.
        hsb = tk.Scrollbar(self._win, orient='horizontal')
        hsb.pack(side='bottom', fill='x')
        vsb = tk.Scrollbar(self._win, orient='vertical')
        vsb.pack(side='right', fill='y')

        self._text = tk.Text(
            self._win, wrap='none', state='disabled',
            yscrollcommand=vsb.set, xscrollcommand=hsb.set,
            padx=10, pady=8, bg='white',
        )
        self._text.pack(side='left', fill='both', expand=True)
        vsb.config(command=self._text.yview)
        hsb.config(command=self._text.xview)

        self._font = tkfont.Font(family='Courier New', size=10)
        self._font_h1 = tkfont.Font(family='Courier New', size=13, weight='bold')
        self._font_h2 = tkfont.Font(family='Courier New', size=11, weight='bold')
        self._font_bold = tkfont.Font(family='Courier New', size=10, weight='bold')

        t = self._text
        t.tag_config('h1', font=self._font_h1, spacing1=4, spacing3=6)
        t.tag_config('h2', font=self._font_h2, spacing1=8, spacing3=4)
        t.tag_config('body', font=self._font)
        t.tag_config('bullet', font=self._font, lmargin1=20, lmargin2=34)
        t.tag_config('tablerow', font=self._font)
        t.tag_config('tablehead', font=self._font_bold)
        t.tag_config('nav', font=self._font)
        t.tag_config('nav_plain', font=self._font, foreground='gray40')

        # Подсветка навигационных ссылок — как у обычных ссылок в тексте.
        for nav_tag in ('nav_back', 'nav_index'):
            t.tag_config(nav_tag, foreground='blue', underline=True)
            t.tag_bind(nav_tag, '<Enter>', lambda e: t.config(cursor='hand2'))
            t.tag_bind(nav_tag, '<Leave>', lambda e: t.config(cursor=''))

        t.tag_bind('nav_back', '<Button-1>', self._on_back)
        t.tag_bind('nav_index', '<Button-1>',
                   lambda e: self._show(_INDEX_FILE, remember=False))

        # Перепаковка абзацев при изменении ширины окна.
        t.bind('<Configure>', self._on_configure)
        self._win.protocol('WM_DELETE_WINDOW', self._on_close)

    def _on_close(self):
        self._win.destroy()
        self._win = None
        self._history = []
        self._current = None

    def _on_configure(self, event):
        if event.widget is not self._text:
            return
        width = event.width
        if self._last_width and abs(width - self._last_width) > 10:
            self._last_width = width
            if self._current:
                self._show(self._current, remember=False)
        else:
            self._last_width = width

    # ---------------- навигация ----------------

    def _show(self, filename, remember=True):
        if remember and self._current and self._current != filename:
            self._history.append(self._current)
        self._current = filename
        self._render(filename)

    def _on_back(self, event=None):
        if not self._history:
            return
        prev = self._history.pop()
        self._show(prev, remember=False)

    # ---------------- рендер ----------------

    def _wrap_width(self):
        """Ширина переноса обычного текста в символах."""
        width_px = self._text.winfo_width()
        if width_px <= 1:
            return _DEFAULT_WRAP
        char_px = max(self._font.measure('M'), 1)
        return max(_MIN_WRAP, (width_px - 20) // char_px)

    def _render(self, filename):
        text = self._text
        text.config(state='normal')
        text.delete('1.0', 'end')
        self._link_seq = 0

        self._render_nav(filename)

        path = os.path.join(_DOCS_HELP_DIR, filename)
        try:
            with open(path, encoding='utf-8') as fh:
                lines = fh.read().splitlines()
        except OSError as exc:
            text.insert('end', f'Не удалось открыть справку: {exc}\n', 'body')
            text.config(state='disabled')
            return

        i = 0
        while i < len(lines):
            stripped = lines[i].strip()
            # Служебный блок «Источник» пользователю не показываем.
            if stripped.startswith('#') and stripped.lstrip('#').strip() == 'Источник':
                break
            if stripped.startswith('|'):
                block = []
                while i < len(lines) and lines[i].strip().startswith('|'):
                    block.append(lines[i])
                    i += 1
                self._render_table(block)
                continue
            if stripped.startswith('# '):
                text.insert('end', stripped[2:] + '\n\n', 'h1')
            elif stripped.startswith('## '):
                text.insert('end', stripped[3:] + '\n', 'h2')
            elif stripped.startswith('- '):
                self._insert_wrapped(stripped[2:], 'bullet', indent='      ', prefix='  \u2022  ')
            elif stripped:
                self._insert_wrapped(stripped, 'body', indent='')
                text.insert('end', '\n\n', 'body')
            i += 1

        text.yview_moveto(0.0)
        text.xview_moveto(0.0)
        text.config(state='disabled')

    def _render_nav(self, filename):
        if filename == _INDEX_FILE:
            return
        if self._history:
            self._text.insert('end', '\u2190 Назад', ('nav', 'nav_back'))
            self._text.insert('end', '    \u00b7    ', 'nav_plain')
        self._text.insert('end', 'Содержание', ('nav', 'nav_index'))
        self._text.insert('end', '\n\n', 'body')

    def _insert_wrapped(self, content, base_tag, indent='', prefix=''):
        """Обычный текст: ручной перенос по ширине окна, ссылки внутри."""
        width = self._wrap_width()
        segments = []
        pos = 0
        for m in _LINK_RE.finditer(content):
            if m.start() > pos:
                segments.append((content[pos:m.start()], None))
            segments.append((m.group(1), m.group(2)))
            pos = m.end()
        if pos < len(content):
            segments.append((content[pos:], None))

        for k, (chunk, target) in enumerate(segments):
            if target is not None:
                self._insert_link(chunk, target, base_tag)
                continue
            if not chunk:
                continue
            wrapped = textwrap.wrap(
                chunk, width=width,
                initial_indent=prefix if k == 0 else '',
                subsequent_indent=indent,
            ) or ['']
            for line in wrapped:
                self._text.insert('end', line + '\n', base_tag)
        if segments and segments[-1][1] is None:
            return
        self._text.insert('end', '\n', base_tag)

    def _insert_link(self, label, target, base_tag):
        self._link_seq += 1
        ltag = f'link{self._link_seq}'
        self._text.tag_config(ltag, foreground='blue', underline=True)
        self._text.tag_bind(ltag, '<Button-1>',
                            lambda e, t=target: self._open_link(t))
        self._text.insert('end', label, (base_tag, ltag))

    def _open_link(self, target):
        path = os.path.join(_DOCS_HELP_DIR, target)
        if not os.path.isfile(path):
            messagebox.showinfo(
                'Справка',
                f'Раздел не найден: {target}',
                parent=self._win,
            )
            return
        self._show(target)

    # ---------------- таблицы ----------------

    def _render_table(self, block):
        rows = []
        for raw in block:
            cells = [c.strip() for c in raw.strip().strip('|').split('|')]
            if cells and all(set(c) <= set('-: ') and c for c in cells):
                continue  # строка-разделитель |---|
            rows.append(cells)
        if not rows:
            return

        ncols = max(len(r) for r in rows)
        widths = [0] * ncols
        for r in rows:
            for j, cell in enumerate(r):
                widths[j] = max(widths[j], _visual_len(cell))

        for idx, r in enumerate(rows):
            # Добиваем ячейку до «ширина колонки + распорка» пробелами:
            # начало следующей колонки фиксировано, распорка зарезервирована
            # слева от него. Слияние колонок невозможно.
            base = 'tablehead' if idx == 0 else 'tablerow'
            for j, cell in enumerate(r):
                self._insert_rich_cell(cell, base)
                if j < ncols - 1:
                    pad = widths[j] - _visual_len(cell) + _GAP_CHARS
                    self._text.insert('end', ' ' * max(pad, _GAP_CHARS), base)
            self._text.insert('end', '\n', base)
        self._text.insert('end', '\n', 'body')

    def _insert_rich_cell(self, cell, base_tag):
        pos = 0
        for m in _LINK_RE.finditer(cell):
            if m.start() > pos:
                self._text.insert('end', cell[pos:m.start()], base_tag)
            self._insert_link(m.group(1), m.group(2), base_tag)
            pos = m.end()
        if pos < len(cell):
            self._text.insert('end', cell[pos:], base_tag)
