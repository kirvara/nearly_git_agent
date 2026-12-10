# ui/console_ui/tab.py

"""Построение виджетов вкладки «Консоль».

Только построение UI. Логика (поиск, меню, буфер, скролл, выполнение
команд) — в отдельных модулях ui.console_ui.* и подключается через
колбэки, привязанные здесь.

Атрибуты gui, которые создаются и должны сохраняться:
    gui.console_input, gui.console_output,
    gui.find_frame, gui.find_entry, gui.find_visible, gui.find_query,
    gui.console_status, gui.execute_button.

Отложенные импорты (lazy import) — потому что модули
ui.console_ui.find, ui.console_ui.scroll, ui.console_ui.clipboard,
ui.console_ui.execute создаются на шагах 8-9. К моменту
подключения ui/console_ui/tab.py в ui/gui.py (шаг 10) они будут
на месте.
"""

import tkinter as tk
from tkinter import ttk

from ui.layout import attach_layout_indicator


def _execute(gui):
    """Отложенный вызов execute_console_command."""
    from ui.console_ui import execute
    return execute.execute_console_command(gui)


def _show_input_menu(gui, event):
    """Отложенный вызов show_input_menu."""
    from ui.console_ui import clipboard
    return clipboard.show_input_menu(gui, event)


def _show_output_menu(gui, event):
    """Отложенный вызов show_output_menu."""
    from ui.console_ui import clipboard
    return clipboard.show_output_menu(gui, event)


def _paste(gui):
    """Отложенный вызов paste_to_input."""
    from ui.console_ui import clipboard
    return clipboard.paste_to_input(gui)


def _copy_input(gui):
    """Отложенный вызов copy_from_input."""
    from ui.console_ui import clipboard
    return clipboard.copy_from_input(gui)


def _cut_input(gui):
    """Отложенный вызов cut_from_input."""
    from ui.console_ui import clipboard
    return clipboard.cut_from_input(gui)


def _select_all_input(gui):
    """Отложенный вызов select_all_input."""
    from ui.console_ui import clipboard
    return clipboard.select_all_input(gui)


def _copy_output(gui):
    """Отложенный вызов copy_from_output."""
    from ui.console_ui import clipboard
    return clipboard.copy_from_output(gui)


def _select_all_output(gui):
    """Отложенный вызов select_all_output."""
    from ui.console_ui import clipboard
    return clipboard.select_all_output(gui)


def _scroll_top(gui):
    """Отложенный вызов scroll_to_top."""
    from ui.console_ui import scroll
    return scroll.scroll_to_top(gui)


def _scroll_bottom(gui):
    """Отложенный вызов scroll_to_bottom."""
    from ui.console_ui import scroll
    return scroll.scroll_to_bottom(gui)


def _find_next(gui):
    """Отложенный вызов find_next."""
    from ui.console_ui import find
    return find.find_next(gui)


def _find_prev(gui):
    """Отложенный вызов find_prev."""
    from ui.console_ui import find
    return find.find_prev(gui)


def _hide_find(gui):
    """Отложенный вызов hide_find_panel."""
    from ui.console_ui import find
    return find.hide_find_panel(gui)


def build_console_tab(gui):
    """Построить вкладку 'Консоль' внутри gui.tab_console."""
    tab = gui.tab_console

    input_frame = tk.Frame(tab, bg='#34495e', height=50)
    input_frame.pack(fill=tk.X)
    input_frame.pack_propagate(False)

    attach_layout_indicator(input_frame, gui)

    tk.Label(
        input_frame,
        text='>',
        font=('Consolas', 12, 'bold'),
        bg='#34495e',
        fg='#2ecc71'
    ).pack(side=tk.LEFT, padx=(0, 5))

    gui.console_input = tk.Entry(
        input_frame,
        font=('Consolas', 11),
        bg='#ecf0f1',
        fg='#2c3e50'
    )
    gui.console_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=10)

    gui.console_input.bind('<Return>', lambda e: _execute(gui))
    gui.console_input.bind('<Button-3>', lambda e: _show_input_menu(gui, e))
    gui.console_input.bind('<Control-v>', lambda e: _paste(gui))
    gui.console_input.bind('<Control-c>', lambda e: _copy_input(gui))
    gui.console_input.bind('<Control-x>', lambda e: _cut_input(gui))
    gui.console_input.bind('<Control-a>', lambda e: _select_all_input(gui))

    execute_button = tk.Button(
        input_frame,
        text='Выполнить',
        command=lambda: _execute(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white'
    )
    execute_button.pack(side=tk.RIGHT, padx=10)

    # Ссылка на кнопку «Выполнить» для фонового кода: background.py
    # дезейблит кнопку на время фонового задания и возвращает после
    # завершения (см. _set_execute_button в background.py).
    gui.execute_button = execute_button

    # Статус-лейбл тулбара консоли: сюда идут спиннеры фоновых
    # заданий вкладки (например, барьер тестов). Аналог git_status
    # на вкладке Git. side=RIGHT после кнопки — лейбл левее кнопки.
    gui.console_status = tk.Label(
        input_frame,
        text='',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='#bdc3c7'
    )
    gui.console_status.pack(side=tk.RIGHT, padx=(0, 5))

    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    gui.find_frame = tk.Frame(output_container, bg='#34495e', height=40)
    gui.find_frame.pack_propagate(False)

    tk.Label(
        gui.find_frame,
        text='Поиск:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(10, 5))

    gui.find_entry = tk.Entry(
        gui.find_frame,
        font=('Consolas', 10),
        bg='#ecf0f1',
        fg='#2c3e50',
        width=30
    )
    gui.find_entry.pack(side=tk.LEFT, padx=5, pady=5)
    gui.find_entry.bind('<Return>', lambda e: _find_next(gui))

    tk.Button(
        gui.find_frame,
        text='Далее',
        command=lambda: _find_next(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    tk.Button(
        gui.find_frame,
        text='Ранее',
        command=lambda: _find_prev(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    tk.Button(
        gui.find_frame,
        text='Закрыть',
        command=lambda: _hide_find(gui),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    main_frame = tk.Frame(output_container, bg='#2c3e50')
    main_frame.pack(fill=tk.BOTH, expand=True)

    gui.console_output = tk.Text(
        main_frame,
        font=('Consolas', 10),
        wrap=tk.WORD,
        bg='#2c3e50',
        fg='#ecf0f1',
        insertbackground='white',
        padx=8,
        pady=8,
        bd=0,
        highlightthickness=0
    )
    gui.console_output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    gui.console_output.bind('<Button-3>', lambda e: _show_output_menu(gui, e))
    gui.console_output.bind('<Control-c>', lambda e: _copy_output(gui))
    gui.console_output.bind('<Control-a>', lambda e: _select_all_output(gui))

    scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: _scroll_top(gui),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    scrollbar = ttk.Scrollbar(
        scroll_frame,
        orient=tk.VERTICAL,
        command=gui.console_output.yview
    )
    scrollbar.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    gui.console_output.config(yscrollcommand=scrollbar.set)

    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: _scroll_bottom(gui),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    gui.console_output.insert(tk.END, 'NearlyGitAgent GUI v0.2\n')
    gui.console_output.insert(tk.END, '=' * 50 + '\n')
    gui.console_output.insert(tk.END, 'Введите команду (например: помощь)\n')
    gui.console_output.insert(tk.END, 'Ctrl+F — поиск, F3 — далее, Shift+F3 — ранее\n')
    gui.console_output.insert(
        tk.END,
        'Индикатор раскладки слева (ENG — зелёный, РУС — красный)\n',
    )
    gui.console_output.insert(
        tk.END,
        'Горячие клавиши работают в английской раскладке\n\n',
    )
    gui.console_output.config(state=tk.DISABLED)

    gui.console_output.tag_config(
        'find_all',
        background='#f39c12',
        foreground='#2c3e50',
    )
    gui.console_output.tag_config(
        'find_current',
        background='#e74c3c',
        foreground='white',
    )
