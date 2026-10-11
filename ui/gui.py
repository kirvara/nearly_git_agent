# -*- coding: utf-8 -*-
"""
Графический интерфейс NearlyGitAgent (Tkinter).

Главное окно с вкладками:
- Консоль — ввод команд
- Тесты — запуск тестов
- Git — git-операции
- Файлы — работа с файлами
- Настройки — параметры

Горячие клавиши (английская раскладка):
  Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+A, Ctrl+F, F3, Shift+F3, Escape
Индикатор раскладки показывает текущий язык ввода (ENG/РУС).

Таймер архивации:
- Раз в 60 секунд _archive_tick проверяет should_archive.
- Диалог с тремя кнопками: Сделать / Отложить 15 мин / Больше не спрашивать.
- agent.busy (из core.agent) — не дёргать, пока идёт другая операция.
"""

import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

from ui.layout import get_keyboard_layout, attach_layout_indicator
from core import settings as app_settings
from core import journal as app_journal


class NearlyGitAgentGUI:
    """Главное окно GUI NearlyGitAgent."""

    def __init__(self, root, agent):
        """
        Инициализация GUI.
        
        Параметры:
        - root: главное окно Tk
        - agent: экземпляр Agent
        """
        self.root = root
        self.agent = agent

        # Корень проекта — из agent.cwd (единый источник правды).
        # Используется для доступа к журналу архивации.
        self.project_root = Path(self.agent.cwd) if self.agent.cwd else Path.cwd()

        # Состояние таймера архивации.
        # _archive_snooze_until — in-memory: «Отложить» действует
        # до перезапуска. _archive_timer_id — id текущего after().
        self._archive_snooze_until = 0.0
        self._archive_timer_id = None

        self.root.title('NearlyGitAgent v0.2')
        self.root.geometry('1200x800')
        self.root.configure(bg='#ecf0f1')

        # Стиль
        style = ttk.Style()
        style.theme_use('clam')

        # Состояние поиска
        self.find_visible = False
        self.find_query = ''

        # Настройки — загружаем до UI, чтобы вкладки видели их
        self.settings_data, settings_restored = app_settings.ensure_settings_file()

        # Статус-бар (создаём раньше вкладок — вкладки могут обращаться)
        self.status_bar = tk.Label(
            root,
            text='Готов',
            bd=1,
            relief=tk.SUNKEN,
            anchor=tk.W,
            bg='#ecf0f1',
            font=('Segoe UI', 9)
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        # Меню
        self.create_menu()

        # Вкладки
        self.create_notebook()

        # ==================== Глобальные горячие клавиши (англ.) ====================
        self.root.bind('<Control-f>', lambda e: self.show_find_panel())
        self.root.bind('<F3>', lambda e: self.find_next())
        self.root.bind('<Shift-F3>', lambda e: self.find_prev())
        self.root.bind('<Escape>', lambda e: self.hide_find_panel())

        # Закрытие
        self.root.protocol('WM_DELETE_WINDOW', self.on_closing)

        # Запустить индикатор раскладки
        self.update_layout_indicator()

        # Если настройки были восстановлены — сообщить
        if settings_restored:
            self.notify(
                'Файл настроек отсутствовал или был повреждён.\n'
                'Восстановлены настройки по умолчанию.'
            )

        # Проверка незакрытых неудач архивации — после отрисовки окна,
        # чтобы модальный диалог не блокировал старт.
        self.root.after(300, self._check_pending_archives)

        # Таймер авто-архивации: первый тик через 60 сек.
        self._schedule_archive_tick()

    def notify(self, message, kind='info'):
        """Показать уведомление в соответствии с настройками.

        Параметры:
        - message: текст сообщения
        - kind: 'info' | 'warning' | 'error' (для messagebox)
        """
        if self.settings_data.get('notify_statusbar', True):
            try:
                self.status_bar.config(text=message)
            except tk.TclError:
                pass

        if self.settings_data.get('notify_messagebox', True):
            if kind == 'error':
                messagebox.showerror('Ошибка', message)
            elif kind == 'warning':
                messagebox.showwarning('Внимание', message)
            else:
                messagebox.showinfo('Информация', message)

    def _check_pending_archives(self):
        """Проверить незакрытые неудачи архивации при старте GUI.

        Вызывается отложенно из __init__ (root.after), чтобы окно
        успело отрисоваться. Если незакрытых неудач нет — тишина.
        Иначе — уведомление (по настройкам notify_*).
        """
        try:
            pending = app_journal.pending_entries(self.project_root)
        except Exception as e:
            self.notify(f'Не удалось прочитать журнал архивации: {e}',
                        kind='error')
            return

        if not pending:
            return

        msg = app_journal.format_pending_message(pending)
        self.notify(msg, kind='warning')

    # ==================== Таймер архивации ====================

    def _schedule_archive_tick(self):
        """Запланировать следующий тик таймера архивации (60 сек)."""
        self._archive_timer_id = self.root.after(60_000, self._archive_tick)

    def _archive_tick(self):
        """Тик таймера: проверить, не пора ли предложить архивацию.

        Порядок проверок:
        1. Авто-архивация выключена (archive_enabled=False) → молчим.
        2. Отложено пользователем (_archive_snooze_until) → молчим.
        3. Идёт другая операция (agent.busy) → молчим.
        4. should_archive решает.
        5. Диалог с тремя кнопками.
        """
        from datetime import datetime
        from core.files import get_changed_files
        from core.archive import should_archive

        try:
            # 1. Авто-архивация выключена
            if not self.settings_data.get('archive_enabled', False):
                self._schedule_archive_tick()
                return

            # 2. Отложено
            if time.time() < self._archive_snooze_until:
                self._schedule_archive_tick()
                return

            # 3. Идёт другая операция
            if self.agent.busy:
                self._schedule_archive_tick()
                return

            # 4. Пора?
            files = get_changed_files(self.agent.cwd)
            reason = should_archive(files, self.settings_data,
                                    now=datetime.now())
            if reason is None:
                self._schedule_archive_tick()
                return

            # 5. Диалог
            last_ts = self.settings_data.get('last_archive_time', 0) or 0
            if last_ts > 0:
                minutes_since = int((time.time() - last_ts) / 60)
            else:
                minutes_since = 0

            answer = self._show_archive_timer_dialog(minutes_since)

            if answer == 'do':
                from ui.git_tab import _do_archive
                _do_archive(self)
            elif answer == 'snooze':
                self._archive_snooze_until = time.time() + 15 * 60
            elif answer == 'never':
                self.settings_data['archive_enabled'] = False
                try:
                    app_settings.save_settings(self.settings_data)
                except Exception:
                    pass

        except Exception as e:
            try:
                self.notify(f'Ошибка таймера архивации: {e}', kind='error')
            except Exception:
                pass

        self._schedule_archive_tick()

    def _show_archive_timer_dialog(self, minutes_since):
        """Диалог таймера: Сделать / Отложить 15 мин / Больше не спрашивать.

        Возвращает: 'do' | 'snooze' | 'never'.
        Крестик = 'snooze' (закрыл = отложил, не «нет навсегда»).
        """
        dialog = tk.Toplevel(self.root)
        dialog.title('Архивация')
        dialog.geometry('460x200')
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg='#ecf0f1')

        result = {'answer': 'snooze'}

        if minutes_since > 0:
            question = f'Работа не архивировалась {minutes_since} мин.'
        else:
            question = 'Работа ещё не архивировалась.'

        tk.Label(
            dialog,
            text=question,
            font=('Segoe UI', 11),
            bg='#ecf0f1',
            fg='#2c3e50',
        ).pack(pady=(20, 5))

        tk.Label(
            dialog,
            text='Создать архив изменений?',
            font=('Segoe UI', 11, 'bold'),
            bg='#ecf0f1',
            fg='#2c3e50',
        ).pack(pady=(0, 20))

        btn_frame = tk.Frame(dialog, bg='#ecf0f1')
        btn_frame.pack(pady=10)

        def close(answer):
            result['answer'] = answer
            dialog.destroy()

        tk.Button(
            btn_frame,
            text='Сделать',
            command=lambda: close('do'),
            bg='#27ae60',
            fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=20, pady=5,
            bd=0,
            cursor='hand2',
            activebackground='#229954',
            activeforeground='white',
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            btn_frame,
            text='Отложить 15 мин',
            command=lambda: close('snooze'),
            bg='#3498db',
            fg='white',
            font=('Segoe UI', 10),
            padx=20, pady=5,
            bd=0,
            cursor='hand2',
            activebackground='#2980b9',
            activeforeground='white',
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            btn_frame,
            text='Больше не спрашивать',
            command=lambda: close('never'),
            bg='#95a5a6',
            fg='white',
            font=('Segoe UI', 10),
            padx=20, pady=5,
            bd=0,
            cursor='hand2',
            activebackground='#7f8c8d',
            activeforeground='white',
        ).pack(side=tk.LEFT, padx=5)

        # Крестик = отложить (не «нет навсегда»)
        dialog.protocol('WM_DELETE_WINDOW', lambda: close('snooze'))

        # Enter = Сделать (удобно), Escape = Отложить
        dialog.bind('<Return>', lambda e: close('do'))
        dialog.bind('<Escape>', lambda e: close('snooze'))

        dialog.wait_window()
        return result['answer']

    # ==================== Меню ====================

    def create_menu(self):
        """Создать главное меню."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label='Файл', menu=file_menu)
        file_menu.add_command(label='Выход', command=self.on_closing)

        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label='Правка', menu=edit_menu)
        edit_menu.add_command(label='Вырезать', command=self.edit_cut, accelerator='Ctrl+X')
        edit_menu.add_command(label='Копировать', command=self.edit_copy, accelerator='Ctrl+C')
        edit_menu.add_command(label='Вставить', command=self.edit_paste, accelerator='Ctrl+V')
        edit_menu.add_separator()
        edit_menu.add_command(label='Выделить всё', command=self.edit_select_all, accelerator='Ctrl+A')
        edit_menu.add_separator()
        edit_menu.add_command(label='Найти в выводе', command=self.show_find_panel, accelerator='Ctrl+F')
        edit_menu.add_command(label='Найти далее', command=self.find_next, accelerator='F3')
        edit_menu.add_command(label='Найти ранее', command=self.find_prev, accelerator='Shift+F3')

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label='Помощь', menu=help_menu)
        help_menu.add_command(label='О программе', command=self.show_about)

    def create_notebook(self):
        """Создать вкладки."""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_console = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_console, text='Консоль')
        self.build_console_tab()

        self.tab_tests = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_tests, text='Тесты')
        from ui.tests_tab import build_tests_tab
        build_tests_tab(self)

        self.tab_git = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_git, text='Git')
        from ui.git_tab import build_git_tab
        build_git_tab(self)

        self.tab_files = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_files, text='Файлы')
        from ui.files_tab import build_files_tab
        build_files_tab(self)

        self.tab_settings = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_settings, text='Настройки')
        from ui.settings_tab import build_settings_tab
        build_settings_tab(self)

    def build_console_tab(self):
        """Построить вкладку 'Консоль'."""
        input_frame = tk.Frame(self.tab_console, bg='#34495e', height=50)
        input_frame.pack(fill=tk.X)
        input_frame.pack_propagate(False)

        attach_layout_indicator(input_frame, self)

        tk.Label(
            input_frame,
            text='>',
            font=('Consolas', 12, 'bold'),
            bg='#34495e',
            fg='#2ecc71'
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.console_input = tk.Entry(
            input_frame,
            font=('Consolas', 11),
            bg='#ecf0f1',
            fg='#2c3e50'
        )
        self.console_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=10)

        self.console_input.bind('<Return>', lambda e: self.execute_console_command())
        self.console_input.bind('<Button-3>', self.show_input_menu)
        self.console_input.bind('<Control-v>', lambda e: self.paste_to_input())
        self.console_input.bind('<Control-c>', lambda e: self.copy_from_input())
        self.console_input.bind('<Control-x>', lambda e: self.cut_from_input())
        self.console_input.bind('<Control-a>', lambda e: self.select_all_input())

        tk.Button(
            input_frame,
            text='Выполнить',
            command=self.execute_console_command,
            bg='#27ae60',
            fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=15,
            bd=0,
            activebackground='#229954',
            activeforeground='white'
        ).pack(side=tk.RIGHT, padx=10)

        output_container = tk.Frame(self.tab_console, bg='#2c3e50')
        output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.find_frame = tk.Frame(output_container, bg='#34495e', height=40)
        self.find_frame.pack_propagate(False)

        tk.Label(
            self.find_frame,
            text='Поиск:',
            font=('Segoe UI', 10),
            bg='#34495e',
            fg='white'
        ).pack(side=tk.LEFT, padx=(10, 5))

        self.find_entry = tk.Entry(
            self.find_frame,
            font=('Consolas', 10),
            bg='#ecf0f1',
            fg='#2c3e50',
            width=30
        )
        self.find_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self.find_entry.bind('<Return>', lambda e: self.find_next())

        tk.Button(
            self.find_frame,
            text='Далее',
            command=self.find_next,
            bg='#3498db',
            fg='white',
            font=('Segoe UI', 9),
            bd=0,
            padx=10
        ).pack(side=tk.LEFT, padx=3)

        tk.Button(
            self.find_frame,
            text='Ранее',
            command=self.find_prev,
            bg='#3498db',
            fg='white',
            font=('Segoe UI', 9),
            bd=0,
            padx=10
        ).pack(side=tk.LEFT, padx=3)

        tk.Button(
            self.find_frame,
            text='Закрыть',
            command=self.hide_find_panel,
            bg='#95a5a6',
            fg='white',
            font=('Segoe UI', 9),
            bd=0,
            padx=10
        ).pack(side=tk.LEFT, padx=3)

        main_frame = tk.Frame(output_container, bg='#2c3e50')
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.console_output = tk.Text(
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
        self.console_output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.console_output.bind('<Button-3>', self.show_output_menu)
        self.console_output.bind('<Control-c>', lambda e: self.copy_from_output())
        self.console_output.bind('<Control-a>', lambda e: self.select_all_output())

        scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
        scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_frame.pack_propagate(False)

        tk.Button(
            scroll_frame,
            text='⬆',
            command=self.scroll_to_top,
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
            command=self.console_output.yview
        )
        scrollbar.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.console_output.config(yscrollcommand=scrollbar.set)

        tk.Button(
            scroll_frame,
            text='⬇',
            command=self.scroll_to_bottom,
            bg='#34495e',
            fg='white',
            font=('Segoe UI', 14, 'bold'),
            bd=0,
            relief=tk.FLAT,
            activebackground='#2c3e50',
            activeforeground='white',
            cursor='hand2'
        ).pack(side=tk.BOTTOM, fill=tk.X)

        self.console_output.insert(tk.END, 'NearlyGitAgent GUI v0.2\n')
        self.console_output.insert(tk.END, '=' * 50 + '\n')
        self.console_output.insert(tk.END, 'Введите команду (например: помощь)\n')
        self.console_output.insert(tk.END, 'Ctrl+F — поиск, F3 — далее, Shift+F3 — ранее\n')
        self.console_output.insert(tk.END, 'Индикатор раскладки слева (ENG — зелёный, РУС — красный)\n')
        self.console_output.insert(tk.END, 'Горячие клавиши работают в английской раскладке\n\n')
        self.console_output.config(state=tk.DISABLED)

        self.console_output.tag_config('find_all', background='#f39c12', foreground='#2c3e50')
        self.console_output.tag_config('find_current', background='#e74c3c', foreground='white')

    def update_layout_indicator(self):
        """Обновить индикатор раскладки клавиатуры."""
        pass

    def scroll_to_top(self):
        """Прокрутить в начало вывода."""
        self.console_output.see('1.0')
        self.console_output.yview_moveto(0)

    def scroll_to_bottom(self):
        """Прокрутить в конец вывода."""
        self.console_output.see(tk.END)
        self.console_output.yview_moveto(1.0)

    def show_find_panel(self):
        """Показать панель поиска."""
        if not self.find_visible:
            self.find_frame.pack(fill=tk.X, before=self.console_output.master)
            self.find_visible = True
        self.find_entry.focus_set()
        self.find_entry.select_range(0, tk.END)
        return 'break'

    def hide_find_panel(self):
        """Скрыть панель поиска."""
        if self.find_visible:
            self.find_frame.pack_forget()
            self.find_visible = False
        self.console_output.tag_remove('find_all', '1.0', tk.END)
        self.console_output.tag_remove('find_current', '1.0', tk.END)
        return 'break'

    def highlight_all(self, query):
        """Подсветить все вхождения запроса."""
        self.console_output.tag_remove('find_all', '1.0', tk.END)
        self.console_output.tag_remove('find_current', '1.0', tk.END)
        if not query:
            return 0
        count = 0
        start = '1.0'
        while True:
            pos = self.console_output.search(query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f'{pos}+{len(query)}c'
            self.console_output.tag_add('find_all', pos, end)
            start = end
            count += 1
        return count

    def find_next(self):
        """Найти следующее вхождение."""
        query = self.find_entry.get().strip()
        if not query:
            return 'break'
        self.find_query = query
        count = self.highlight_all(query)
        pos = self.console_output.search(query, tk.INSERT, stopindex=tk.END, nocase=True)
        if not pos:
            pos = self.console_output.search(query, '1.0', stopindex=tk.END, nocase=True)
        if pos:
            end = f'{pos}+{len(query)}c'
            self.console_output.tag_remove('find_current', '1.0', tk.END)
            self.console_output.tag_add('find_current', pos, end)
            self.console_output.mark_set(tk.INSERT, end)
            self.console_output.see(pos)
            self.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
        else:
            self.status_bar.config(text=f'Не найдено: "{query}"')
        return 'break'

    def find_prev(self):
        """Найти предыдущее вхождение."""
        query = self.find_entry.get().strip()
        if not query:
            return 'break'
        self.find_query = query
        count = self.highlight_all(query)
        pos = self.console_output.search(query, tk.INSERT, stopindex='1.0', backwards=True, nocase=True)
        if not pos:
            pos = self.console_output.search(query, tk.END, stopindex='1.0', backwards=True, nocase=True)
        if pos:
            end = f'{pos}+{len(query)}c'
            self.console_output.tag_remove('find_current', '1.0', tk.END)
            self.console_output.tag_add('find_current', pos, end)
            self.console_output.mark_set(tk.INSERT, pos)
            self.console_output.see(pos)
            self.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
        else:
            self.status_bar.config(text=f'Не найдено: "{query}"')
        return 'break'

    def show_input_menu(self, event):
        """Показать контекстное меню (правый клик) для поля ввода."""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label='Вырезать', command=self.cut_from_input)
        menu.add_command(label='Копировать', command=self.copy_from_input)
        menu.add_command(label='Вставить', command=self.paste_to_input)
        menu.add_separator()
        menu.add_command(label='Выделить всё', command=self.select_all_input)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def show_output_menu(self, event):
        """Показать контекстное меню (правый клик) для области вывода."""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label='Копировать', command=self.copy_from_output)
        menu.add_command(label='Выделить всё', command=self.select_all_output)
        menu.add_separator()
        menu.add_command(label='Найти в выводе', command=self.show_find_panel)
        menu.add_separator()
        menu.add_command(label='В начало', command=self.scroll_to_top)
        menu.add_command(label='В конец', command=self.scroll_to_bottom)
        menu.add_separator()
        menu.add_command(label='Очистить вывод', command=self.clear_output)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def paste_to_input(self):
        """Вставить из буфера обмена в поле ввода."""
        try:
            text = self.root.clipboard_get()
            self.console_input.insert(tk.INSERT, text)
        except tk.TclError:
            pass
        return 'break'

    def copy_from_input(self):
        """Копировать выделенное из поля ввода."""
        try:
            if self.console_input.selection_present():
                text = self.console_input.selection_get()
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
        except tk.TclError:
            pass
        return 'break'

    def cut_from_input(self):
        """Вырезать выделенное из поля ввода."""
        try:
            if self.console_input.selection_present():
                text = self.console_input.selection_get()
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
                self.console_input.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass
        return 'break'

    def select_all_input(self):
        """Выделить всё в поле ввода."""
        self.console_input.select_range(0, tk.END)
        self.console_input.icursor(tk.END)
        return 'break'

    def copy_from_output(self):
        """Копировать выделенное из области вывода."""
        try:
            if self.console_output.tag_ranges(tk.SEL):
                text = self.console_output.get(tk.SEL_FIRST, tk.SEL_LAST)
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
        except tk.TclError:
            pass
        return 'break'

    def select_all_output(self):
        """Выделить всё в области вывода."""
        self.console_output.tag_add(tk.SEL, '1.0', tk.END)
        self.console_output.mark_set(tk.INSERT, '1.0')
        self.console_output.see(tk.INSERT)
        return 'break'

    def clear_output(self):
        """Очистить область вывода."""
        self.console_output.config(state=tk.NORMAL)
        self.console_output.delete('1.0', tk.END)
        self.console_output.config(state=tk.DISABLED)

    def edit_cut(self):
        focused = self.root.focus_get()
        if focused == self.console_input:
            self.cut_from_input()

    def edit_copy(self):
        focused = self.root.focus_get()
        if focused == self.console_input:
            self.copy_from_input()
        elif focused == self.console_output:
            self.copy_from_output()

    def edit_paste(self):
        focused = self.root.focus_get()
        if focused == self.console_input:
            self.paste_to_input()

    def edit_select_all(self):
        focused = self.root.focus_get()
        if focused == self.console_input:
            self.select_all_input()
        elif focused == self.console_output:
            self.select_all_output()

    def execute_console_command(self):
        """Выполнить команду в консоли."""
        command = self.console_input.get().strip()
        if not command:
            return

        self.console_input.delete(0, tk.END)

        self.console_output.config(state=tk.NORMAL)
        self.console_output.insert(tk.END, f'> {command}\n')

        try:
            result = self.agent.execute(command)
            self.console_output.insert(tk.END, f'{result}\n\n')
        except Exception as e:
            self.console_output.insert(tk.END, f'ОШИБКА: {e}\n\n')

        self.console_output.see(tk.END)
        self.console_output.config(state=tk.DISABLED)

        if not self.agent.running:
            self.on_closing()

    def show_about(self):
        """О программе."""
        messagebox.showinfo(
            'О программе',
            'NearlyGitAgent v0.2\n\n'
            'Русскоязычный ИИ-агент для работы с кодом.\n'
            'Локальная модель через Ollama.\n\n'
            'Индикатор раскладки (слева от поля ввода):\n'
            '  ● зелёный — ENG\n'
            '  ● красный — РУС\n\n'
            'Горячие клавиши (англ. раскладка):\n'
            '  Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+A\n'
            '  Ctrl+F — поиск в выводе\n'
            '  F3 — далее, Shift+F3 — ранее\n'
            '  Escape — закрыть поиск'
        )

    def on_closing(self):
        """Закрытие окна."""
        # Отменяем запланированный тик таймера, если он есть —
        # чтобы не дёрнулся после destroy.
        if self._archive_timer_id is not None:
            try:
                self.root.after_cancel(self._archive_timer_id)
            except Exception:
                pass
            self._archive_timer_id = None
        self.root.destroy()


def run_gui(agent):
    """
    Запустить GUI.
    
    Параметры:
    - agent: экземпляр Agent
    """
    root = tk.Tk()
    app = NearlyGitAgentGUI(root, agent)
    root.mainloop()