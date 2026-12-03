"""Область вывода вкладки «Git»: виджет Text + помощники.

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).

Что здесь:
- build_output_area(gui) — создать область вывода и закрепить на gui
  (gui.git_output, gui.git_output_tags уже настроены, кнопки ⬆/⬇/скроллбар);
- clear_git_output(gui) — очистить вывод;
- show_git_result(gui, result) — показать результат git-операции
  (раньше — _show_git_result).

Что НЕ здесь: сама git-операция (это git_ops_actions), архивация
(git_archive), коммит (git_commit).
"""

import tkinter as tk
from tkinter import ttk

from ui.spinner import stop_spinner


def build_output_area(gui):
    """Создать область вывода внутри вкладки gui.tab_git.

    Возвращает созданный tk.Text. Закрепляет на gui:
    - gui.git_output — сам Text;
    - gui.git_output_tags — кортеж имён тегов ('ok', 'fail', 'info', 'dim');
    - gui.git_output_container — контейнер области (нужен тулбару,
      чтобы прятать/показывать вывод при переключении на граф).

    Изначальное приветствие печатается здесь же.
    """
    tab = gui.tab_git

    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    main_frame = tk.Frame(output_container, bg='#2c3e50')
    main_frame.pack(fill=tk.BOTH, expand=True)

    output = tk.Text(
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
    output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: output.yview_moveto(0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    sb = ttk.Scrollbar(scroll_frame, orient=tk.VERTICAL, command=output.yview)
    sb.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    output.config(yscrollcommand=sb.set)

    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: output.yview_moveto(1.0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    output.tag_config('ok', foreground='#2ecc71')
    output.tag_config('fail', foreground='#e74c3c')
    output.tag_config('info', foreground='#3498db')
    output.tag_config('dim', foreground='#95a5a6')

    output.insert(tk.END, 'Вкладка «Git»\n', 'info')
    output.insert(tk.END, '=' * 50 + '\n', 'dim')
    output.insert(
        tk.END,
        'Кнопки: Статус / Лог / Диф / Граф. Отдельно — Архив.\n',
        'dim',
    )
    output.insert(tk.END, 'Панель коммита: Тип / Область / Заголовок / Тело.\n', 'dim')
    output.insert(tk.END, '«✨ Сгенерировать» — заполняет поля через Ollama.\n', 'dim')
    output.insert(
        tk.END,
        '«Создать» — коммитит изменения '
        '(с подтверждением или без — см. Настройки).\n',
        'dim',
    )
    output.insert(
        tk.END,
        '«Архив» — создать delta-архив изменённых файлов, '
        'копировать в облако (см. Настройки).\n\n',
        'dim',
    )

    output.config(state=tk.DISABLED)

    gui.git_output = output
    gui.git_output_tags = ('ok', 'fail', 'info', 'dim')
    gui.git_output_container = output_container
    return output


def clear_git_output(gui):
    """Очистить вывод git-операций (раньше — _clear_git_output)."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.delete('1.0', tk.END)
    out.config(state=tk.DISABLED)


def show_git_result(gui, result):
    """Показать результат git-операции (раньше — _show_git_result).

    Завершает спиннер, разблокирует кнопку «Создать».
    """
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, str(result) + '\n')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')
    gui.git_commit_btn.config(state=tk.NORMAL)
