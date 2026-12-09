"""Окно справки NearlyGitAgent: рендер Markdown из docs/help."""

import os
import tkinter as tk
import webbrowser
from tkinter import font as tkfont
from tkinter import messagebox

from core import help_layout as hl
from ui import text_helpers

_DOCS_HELP_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'docs', 'help',
)
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_DOCS_HELP_DIR))

# Документы уровня проекта, подключённые к справке. Хранятся в корне
# проекта — единственный источник, копий в docs/help нет. Резолвер
# (_resolve) сперва ищет страницу в docs/help, затем — эти имена в
# корне. Ссылки из таких документов на страницы справки (console.md и
# т. п.) работают через тот же резолвер.
_PROJECT_DOCS = ('README.md', 'USER_GUIDE.md', 'ARCHITECTURE.md', 'CONVENTIONS.md')

_INDEX_FILE = 'index.md'

# ВРЕМЕННАЯ МЕРА (разработка): в подвале окна справки показывается
# путь страницы от корня проекта (docs/help/...). После отладки
# страниц выключить: SHOW_PATH_IN_HELP = False (или удалить блок).
SHOW_PATH_IN_HELP = True


class HelpWindow:
    """Единственное окно справки с навигацией «Назад»/«Содержание»."""

    _instance = None

    def __init__(self, master):
        self._master = master
        self._win = None
        self._text = None
        self._history = []      # ← после = обязана остаться скобка []
        self._current = None
        self._link_seq = 0
        self._last_width = 0
        self._path_label = None

    # ---------------- публичный вход ----------------

    @classmethod
    def open_section(cls, master, filename):
        win = cls._instance
        if win is None or win._win is None or not win._win.winfo_exists():
            win = cls(master)
            cls._instance = win
            win._build()
        win._show(filename)
        return win._win

    # <<< НОВОЕ: вход для произвольного файла по полному пути
    @classmethod
    def open_path(cls, master, path):
        """Открывает произвольный md-файл в окне читалки.

        В отличие от open_section принимает полный путь к файлу,
        а не имя страницы справки.
        """
        win = cls._instance
        if win is None or win._win is None or not win._win.winfo_exists():
            win = cls(master)
            cls._instance = win
            win._build()
        win._show(path)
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

        # Футер с путём страницы — временная мера разработки.
        if SHOW_PATH_IN_HELP:
            self._path_label = tk.Label(
                self._win, anchor='w', fg='gray40',
                font=('Courier New', 8),
            )
            self._path_label.pack(side='bottom', fill='x')

        # Ссылка «Закрыть» внизу справа. Дублирует крестик: действие то
        # же (_on_close), так что уборка меню выполняется одинаково.
        # Ставим её в футер, а не в верхнюю навигационную строку:
        # та — часть отрендеренного текста, она прокручивается и
        # отсутствует на index.md, а закрытие должно быть видно
        # всегда, на любой странице и при любой прокрутке.
        self._close_label = tk.Label(
            self._win, text='Закрыть', fg='blue', underline=True,
            cursor='hand2', padx=8, pady=2,
        )
        self._close_label.pack(side='bottom', anchor='e')
        self._close_label.bind('<Button-1>', lambda e: self._on_close())

        # Esc закрывает окно справки — как крестик и ссылка «Закрыть».
        self._win.bind('<Escape>', lambda e: self._on_close())

        self._text = tk.Text(
            self._win, wrap='none', state='disabled',
            yscrollcommand=vsb.set, xscrollcommand=hsb.set,
            padx=10, pady=8, bg='white',
        )
        self._text.pack(side='left', fill='both', expand=True)
        vsb.config(command=self._text.yview)
        hsb.config(command=self._text.xview)

        # Копирование из справки: сначала общие хелперы проекта,
        # если они не подходят к этому виджету — собственные хоткеи
        # и контекстное меню (keycode — работают в любой раскладке).
        # Порядок аргументов — (виджет, корень): как в подписях
        # text_helpers. Раньше здесь стояло (master, text) — из-за
        # этого меню становилось ребёнком текста Toplevel, а
        # <Button-3> вешалась на главный корень и переживала закрытие
        # окна (TclError «invalid command name»).
        if not self._install_text_helpers():
            self._install_copy_bindings()

        self._font = tkfont.Font(family='Courier New', size=10)
        self._font_h1 = tkfont.Font(family='Courier New', size=13, weight='bold')
        self._font_h2 = tkfont.Font(family='Courier New', size=11, weight='bold')
        self._font_bold = tkfont.Font(family='Courier New', size=10, weight='bold')

        t = self._text
        t.tag_config('h1', font=self._font_h1, spacing1=4, spacing3=6)
        t.tag_config('h2', font=self._font_h2, spacing1=8, spacing3=4)
        t.tag_config('h3', font=self._font_bold, spacing1=6, spacing3=2)
        t.tag_config('body', font=self._font)
        t.tag_config('bullet', font=self._font, lmargin1=20, lmargin2=34)
        t.tag_config('tablerow', font=self._font)
        t.tag_config('tablehead', font=self._font_bold)
        t.tag_config('nav', font=self._font)
        t.tag_config('nav_plain', font=self._font, foreground='gray40')
        # Код-блоки: тот же моноширинный шрифт (body уже Courier New),
        # серый фон — визуально отделить код от обычного текста.
        t.tag_config('code', font=self._font, background='#f2f2f2')
        
        # Выделение перекрывает код-блоки и ссылки: теги, созданные
        # позже sel, имеют приоритет выше — фон 'code' перебивал фон
        # выделения, а текст оставался белым (selectforeground),
        # и белый на светло-сером не читался.
        t.tag_raise('sel')
        # inactiveselectionbackground есть не во всех сборках Tk.
        try:
            t.config(inactiveselectionbackground='#a8c4de')
        except tk.TclError:
            pass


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

    def _install_text_helpers(self):
        """Пробует подключить общие хелперы. True — если оба сработали."""
        ok = True
        # Справка всегда read-only: «Вставить» в её меню показывается
        # отключённым (вставка в отключённый Text падает с TclError).
        try:
            text_helpers.attach_context_menu(
                self._text, self._master,
                readonly_check=lambda: True,
            )
        except (tk.TclError, TypeError, AttributeError):
            ok = False
        try:
            text_helpers.attach_copy_select_bindings(self._text, self._master)
        except (tk.TclError, TypeError, AttributeError):
            ok = False
        return ok

    def _install_copy_bindings(self):
        """Хоткеи Ctrl+C / Ctrl+A (по keycode — в любой раскладке)
        и меню по правому клику. Работает и на отключённом виджете."""
        t = self._text

        def _copy(event=None):
            try:
                text = t.get('sel.first', 'sel.last')
            except tk.TclError:
                return 'break'
            if text:
                t.clipboard_clear()
                t.clipboard_append(text)
            return 'break'

        def _select_all(event=None):
            t.tag_remove('sel', '1.0', 'end')
            t.tag_add('sel', '1.0', 'end')
            return 'break'

        def _on_key(event):
            if not (event.state & 0x0004):   # нажат Ctrl
                return None
            if event.keycode == 67:          # C
                return _copy(event)
            if event.keycode == 65:          # A
                return _select_all(event)
            return None

        t.bind('<Key>', _on_key)
        t.bind('<Button-1>', lambda e: t.focus_set())
        menu = tk.Menu(self._win, tearoff=0)
        menu.add_command(label='Копировать', command=_copy)
        menu.add_command(label='Выделить всё', command=_select_all)

        def _popup(event):
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        t.bind('<Button-3>', _popup)

    def _on_close(self):
        # Явная уборка: меню хелперов — ребёнок главного корня и не
        # умрёт вместе с окном само. Уничтожаем его руками, чтобы
        # не оставлять сироту в иерархии Tk.
        if self._text is not None:
            menu = getattr(self._text, '_context_menu', None)
            if menu is not None:
                try:
                    menu.destroy()
                except tk.TclError:
                    pass
        self._win.destroy()
        self._win = None
        self._text = None
        self._history = []      # ← здесь тоже скобка []
        self._current = None

    def _on_configure(self, event):
        if event.widget is not self._text:
            return
        w = event.width
        if hl.should_rerender(self._last_width, w):
            self._last_width = w
            if self._current:
                y, x = self._text.yview()[0], self._text.xview()[0]
                self._show(self._current, remember=False)
                self._text.yview_moveto(y)
                self._text.xview_moveto(x)
        else:
            self._last_width = w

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

    # ---------------- резолвер путей ----------------

    def _resolve(self, filename):
        """Путь к странице справки или документу уровня проекта.

        Страницы справки ищутся в docs/help, имена из _PROJECT_DOCS —
        в корне проекта. Если файл не существует ни там, ни там,
        возвращается путь в docs/help: _open_link покажет «не найден».
        """
        path = os.path.join(_DOCS_HELP_DIR, filename)
        if os.path.isfile(path):
            return path
        if filename in _PROJECT_DOCS:
            cand = os.path.join(_PROJECT_ROOT, filename)
            if os.path.isfile(cand):
                return cand
        return path

    # <<< НОВОЕ: полный путь — существующий файл как есть, иначе резолвер
    def _path_of(self, name):
        """Полный путь: существующий файл — как есть, иначе резолвер."""
        if os.path.isfile(name):
            return name
        return self._resolve(name)

    # ---------------- рендер ----------------

    def _wrap_width(self):
        return hl.chars_for_width(self._text.winfo_width(), self._font.measure('M'))

    def _render(self, filename):
        t = self._text
        if self._path_label is not None:
            path = self._path_of(filename)
            try:
                rel = os.path.relpath(path, _PROJECT_ROOT)
            except ValueError:
                rel = path
            self._path_label.config(text=rel.replace(os.sep, '/'))
        t.config(state='normal')
        t.delete('1.0', 'end')
        self._link_seq = 0
        self._render_nav(filename)
        try:
            with open(self._path_of(filename), encoding='utf-8') as fh:
                lines = fh.read().splitlines()
        except OSError as exc:
            t.insert('end', f'Не удалось открыть справку: {exc}\n', 'body')
            t.config(state='disabled')
            return
        for b in hl.parse_blocks(lines):
            if b.kind in ('h1', 'h2', 'h3'):
                t.insert('end', b.text + ('\n\n' if b.kind == 'h1' else '\n'), b.kind)
            elif b.kind == 'table':
                self._render_table(list(b.rows))
            elif b.kind == 'code':
                for line in b.text.split('\n'):
                    t.insert('end', line, 'code')
                    t.insert('end', '\n', 'code')
            else:
                prefix, indent = hl.list_prefix(b)
                tag = 'body' if b.kind == 'paragraph' else 'bullet'
                for ln in hl.wrap_segments(b.text, self._wrap_width(), prefix, indent):
                    self._insert_segments(ln, tag)
                if b.kind == 'paragraph':
                    t.insert('end', '\n', 'body')
        t.yview_moveto(0.0)
        t.xview_moveto(0.0)
        t.config(state='disabled')

    def _insert_segments(self, segments, base_tag, newline=True):
        for s in segments:
            if s.target is not None:
                self._insert_link(s.text, s.target, base_tag)
            else:
                self._text.insert('end', s.text, base_tag)
        if newline:
            self._text.insert('end', '\n', base_tag)

    def _render_nav(self, filename):
        if filename == _INDEX_FILE:
            return
        if self._history:
            self._text.insert('end', '\u2190 Назад', ('nav', 'nav_back'))
            self._text.insert('end', '    \u00b7    ', 'nav_plain')
        self._text.insert('end', 'Содержание', ('nav', 'nav_index'))
        self._text.insert('end', '\n\n', 'body')

    def _insert_link(self, label, target, base_tag):
        self._link_seq += 1
        ltag = f'link{self._link_seq}'
        self._text.tag_config(ltag, foreground='blue', underline=True)
        self._text.tag_bind(ltag, '<Button-1>',
                            lambda e, t=target: self._open_link(t))
        self._text.insert('end', label, (base_tag, ltag))

    def _open_link(self, target):
        if target.startswith(('http://', 'https://')):
            # Внешние ссылки (README и USER_GUIDE их содержат) —
            # в браузер по умолчанию, не внутри окна справки.
            webbrowser.open(target)
            return
        path = self._resolve(target)
        if not os.path.isfile(path):
            messagebox.showinfo(
                'Справка',
                f'Раздел не найден: {target}',
                parent=self._win,
            )
            return
        self._show(target)

    # ---------------- таблицы ----------------

    def _render_table(self, raw):
        rows = hl.parse_table(raw)
        if not rows:
            return
        widths = hl.table_widths(rows)
        ncols = len(widths)
        for idx, r in enumerate(rows):
            base = 'tablehead' if idx == 0 else 'tablerow'
            for j, cell in enumerate(r):
                self._insert_segments(hl.cell_segments(cell), base, newline=False)
                if j < ncols - 1:
                    pad = widths[j] - hl.visual_len(cell) + hl.GAP_CHARS
                    self._text.insert('end', ' ' * max(pad, hl.GAP_CHARS), base)
            self._text.insert('end', '\n', base)
        self._text.insert('end', '\n', 'body')