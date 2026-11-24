"""Поиск и подсветка в выводе консоли.

Перенос из ui/console_tab.py (1:1): show_find_panel, hide_find_panel,
highlight_all, find_next, find_prev.

Состояние в gui: find_frame, find_entry, find_visible, find_query.
Теги Text: find_all, find_current (настраиваются в tab.py).
"""

import tkinter as tk


def show_find_panel(gui):
    """Показать панель поиска и поставить фокус в поле."""
    if not gui.find_visible:
        gui.find_frame.pack(fill=tk.X, before=gui.console_output.master)
        gui.find_visible = True
    gui.find_entry.focus_set()
    gui.find_entry.select_range(0, tk.END)
    return 'break'


def hide_find_panel(gui):
    """Скрыть панель поиска и снять подсветку."""
    if gui.find_visible:
        gui.find_frame.pack_forget()
        gui.find_visible = False
    gui.console_output.tag_remove('find_all', '1.0', tk.END)
    gui.console_output.tag_remove('find_current', '1.0', tk.END)
    return 'break'


def highlight_all(gui, query):
    """Подсветить все вхождения query тегом find_all. Вернуть их число."""
    gui.console_output.tag_remove('find_all', '1.0', tk.END)
    gui.console_output.tag_remove('find_current', '1.0', tk.END)
    if not query:
        return 0
    count = 0
    start = '1.0'
    while True:
        pos = gui.console_output.search(query, start, stopindex=tk.END, nocase=True)
        if not pos:
            break
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_add('find_all', pos, end)
        start = end
        count += 1
    return count


def find_next(gui):
    """Найти следующее вхождение, подсветить текущее, прокрутить."""
    query = gui.find_entry.get().strip()
    if not query:
        return 'break'
    gui.find_query = query
    count = highlight_all(gui, query)
    pos = gui.console_output.search(query, tk.INSERT, stopindex=tk.END, nocase=True)
    if not pos:
        pos = gui.console_output.search(query, '1.0', stopindex=tk.END, nocase=True)
    if pos:
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_remove('find_current', '1.0', tk.END)
        gui.console_output.tag_add('find_current', pos, end)
        gui.console_output.mark_set(tk.INSERT, end)
        gui.console_output.see(pos)
        gui.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
    else:
        gui.status_bar.config(text=f'Не найдено: "{query}"')
    return 'break'


def find_prev(gui):
    """Найти предыдущее вхождение, подсветить текущее, прокрутить."""
    query = gui.find_entry.get().strip()
    if not query:
        return 'break'
    gui.find_query = query
    count = highlight_all(gui, query)
    pos = gui.console_output.search(query, tk.INSERT, stopindex='1.0', backwards=True, nocase=True)
    if not pos:
        pos = gui.console_output.search(query, tk.END, stopindex='1.0', backwards=True, nocase=True)
    if pos:
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_remove('find_current', '1.0', tk.END)
        gui.console_output.tag_add('find_current', pos, end)
        gui.console_output.mark_set(tk.INSERT, pos)
        gui.console_output.see(pos)
        gui.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
    else:
        gui.status_bar.config(text=f'Не найдено: "{query}"')
    return 'break'