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
  Ctrl+F5 — перезапуск программы (с восстановлением контекста)
Индикатор раскладки показывает текущий язык ввода (ENG/РУС).

Таймер архивации:
- Раз в 60 секунд _archive_tick проверяет should_archive.
- Back-off: если проверки подряд пусты, git дёргается реже (до 15 мин).
- Логика back-off — в core.archive_schedule (тестируется отдельно).
- Диалог с тремя кнопками: Сделать / Отложить N мин / Больше не спрашивать.
- agent.busy (из core.agent) — не дёргать, пока идёт другая операция.

Закрытие окна:
- archive_on_close=False — закрываемся сразу.
- archive_on_close_ask=True — диалог
  [Архивировать] [Выход без архивации] [Отмена].
- Иначе — архивируем молча.
- При syntax/pc/cloud — F-диалог, «Отмена» отменяет закрытие.
"""

import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

from ui.layout import get_keyboard_layout, attach_layout_indicator
from core import settings as app_settings
from core import journal as app_journal
from core.licensing import is_pro
from core.single_instance import release_lock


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

        # Проверка лицензии (Pro/Free)
        self.is_pro = is_pro(self.agent.cwd)

        # Корень проекта — из agent.cwd (единый источник правды).
        self.project_root = Path(self.agent.cwd) if self.agent.cwd else Path.cwd()

        # Состояние таймера архивации.
        self._archive_snooze_until = 0.0
        self._archive_timer_id = None
        # Back-off: сколько подряд проверок не дали изменений.
        self._archive_empty_ticks = 0
        # Сколько тиков прошло с момента последней реальной проверки.
        self._archive_ticks_since_check = 0

        version_status = "Pro" if self.is_pro else "Free"
        self.root.title(f'NearGitAgent v0.2 [{version_status}]')
        self.root.geometry('1200x800')
        self.root.configure(bg='#ecf0f1')

        style = ttk.Style()
        style.theme_use('clam')

        self.find_visible = False
        self.find_query = ''

        self.settings_data, settings_restored = app_settings.ensure_settings_file()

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

        self.create_menu()
        self.create_notebook()

        self.root.bind('<Control-f>', lambda e: self.show_find_panel())
        self.root.bind('<F3>', lambda e: self.find_next())
        self.root.bind('<Shift-F3>', lambda e: self.find_prev())
        self.root.bind('<Escape>', lambda e: self.hide_find_panel())
        self.root.bind('<Control-F5>', lambda e: self._on_restart())

        self.root.protocol('WM_DELETE_WINDOW', self.on_closing)

        self.update_layout_indicator()

        if settings_restored:
            self.notify(
                'Файл настроек отсутствовал или был повреждён.\n'
                'Восстановлены настройки по умолчанию.'
            )

        self.root.after(300, self._check_pending_archives)
        self._schedule_archive_tick()

    def notify(self, message, kind='info'):
        """Показать уведомление в соответствии с настройками."""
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
        """Проверить незакрытые неудачи архивации при старте GUI."""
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
        """Тик таймера: проверить, не пора ли предложить архивацию."""
        from datetime import datetime
        from core.files import get_changed_files
        from core.archive import should_archive
        from core.archive_schedule import should_skip_tick, next_empty_ticks

        try:
            if not self.settings_data.get('archive_enabled', False):
                self._schedule_archive_tick()
                return

            if time.time() < self._archive_snooze_until:
                self._schedule_archive_tick()
                return

            if self.agent.busy:
                self._schedule_archive_tick()
                return

            # Back-off: если недавние проверки были пустыми,
            # пропускаем этот тик, чтобы не дёргать git зря.
            if should_skip_tick(
                    self._archive_empty_ticks,
                    self._archive_ticks_since_check):
                self._archive_ticks_since_check += 1
                self._schedule_archive_tick()
                return

            self._archive_ticks_since_check = 0

            files = get_changed_files(self.agent.cwd)
            self._archive_empty_ticks = next_empty_ticks(
                self._archive_empty_ticks, not files
            )

            reason = should_archive(files, self.settings_data,
                                    now=datetime.now())
            if reason is None:
                self._schedule_archive_tick()
                return

            last_ts = self.settings_data.get('last_archive_time', 0) or 0
            if last_ts > 0:
                minutes_since = int((time.time() - last_ts) / 60)
            else:
                minutes_since = 0

            answer = self._show_archive_timer_dialog(minutes_since)

            if answer == 'do':
                from core.archive_flow import do_archive_once
                from core.archive import ArchiveReason
                project_root = self.agent.cwd or ""
                settings_snapshot = dict(self.settings_data)
                try:
                    result = do_archive_once(
                        project_root,
                        settings_snapshot,
                        ArchiveReason.TIMER,
                    )
                except Exception as e:
                    self.notify(f"Ошибка архивации: {e}", kind="error")
                    result = None

                if result is not None:
                    from ui.git.git_archive import (
                        show_syntax_block,
                        show_pc_cloud_error,
                        on_archive_result,
                    )
                    if result.stage == 'syntax':
                        show_syntax_block(self, result)
                    elif result.stage in ('pc', 'cloud'):
                        show_pc_cloud_error(self, result)
                    elif result.stage == 'done':
                        on_archive_result(self, result)
            elif answer == 'snooze':
                snooze_min = int(self.settings_data.get('archive_snooze_minutes', 15))
                self._archive_snooze_until = time.time() + snooze_min * 60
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
        """Диалог таймера: Сделать / Отложить N мин / Больше не спрашивать."""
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
            text=f'Отложить {self.settings_data.get("archive_snooze_minutes", 15)} мин',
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

        dialog.protocol('WM_DELETE_WINDOW', lambda: close('snooze'))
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
        file_menu.add_separator()
        file_menu.add_command(
            label='Перезапуск программы',
            command=self._on_restart,
            accelerator='Ctrl+F5',
        )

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

        archive_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label='Архивация', menu=archive_menu)
        archive_menu.add_command(
            label='Создать дельта-архив', 
            command=lambda: self._run_archive_from_menu()
        )
        archive_menu.add_command(
            label='Создать полный архив', 
            command=lambda: self._run_full_archive_from_menu()
        )

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label='Помощь', menu=help_menu)
        help_menu.add_command(label='О программе', command=self.show_about)

    def _run_archive_from_menu(self):
        """Вызов создания дельта-архива из главного меню."""
        from ui.git.git_archive import run_archive
        run_archive(self)

    def _run_full_archive_from_menu(self):
        """Вызов создания полного архива из главного меню."""
        from ui.git.git_archive import run_full_archive
        run_full_archive(self)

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

        self.tab_editor = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_editor, text='Редактор')
        from ui.editor_tab import build_editor_tab
        build_editor_tab(self)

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

    def _edit_action(self, action):
        """Применить действие к активному виджету (поле ввода, вывод или редактор)."""
        import tkinter as tk
        from ui.text_helpers import _copy_selection, _paste, _select_all
        
        focused = self.root.focus_get()
        if not focused:
            return
            
        try:
            # Если это поле ввода (Entry) — используем его нативные методы
            if isinstance(focused, tk.Entry):
                if action == 'copy':
                    self.copy_from_input()
                elif action == 'paste':
                    self.paste_to_input()
                elif action == 'cut':
                    self.cut_from_input()
                elif action == 'select_all':
                    self.select_all_input()
                return
                
            # Для всех остальных (tk.Text — консоль, git, тесты, редактор) 
            # используем универсальные функции из text_helpers
            if isinstance(focused, tk.Text):
                if action == 'copy':
                    _copy_selection(focused, self.root)
                elif action == 'paste':
                    _paste(focused, self.root)
                elif action == 'select_all':
                    _select_all(focused)
                elif action == 'cut':
                    try:
                        text = focused.get(tk.SEL_FIRST, tk.SEL_LAST)
                        self.root.clipboard_clear()
                        self.root.clipboard_append(text)
                        focused.delete(tk.SEL_FIRST, tk.SEL_LAST)
                    except tk.TclError:
                        pass
        except Exception as e:
            print(f'Edit action error: {e}')

    def edit_cut(self):
        self._edit_action('cut')

    def edit_copy(self):
        self._edit_action('copy')

    def edit_paste(self):
        self._edit_action('paste')

    def edit_select_all(self):
        self._edit_action('select_all')

    def execute_console_command(self):
        """Выполнить команду в консоли.

        Особые случаи (обрабатываются в UI, агенту не передаются):
        - 'очистить' — очистить область вывода, агент не вызывается.
        Особый вывод:
        - 'покажи <файл>' — если включена галочка console_clear_before_show,
          область вывода очищается ПЕРЕД вставкой листинга; после вставки
          курсор и скролл перемещаются в начало.
        """
        command = self.console_input.get().strip()
        if not command:
            return

        self.console_input.delete(0, tk.END)

        # Особый случай: команда 'очистить' — только UI
        if command.lower() == 'очистить':
            self.clear_output()
            return

        # Особый случай: 'покажи <файл>' — очистка и скролл
        parts = command.split(maxsplit=1)
        is_show = (parts[0].lower() == 'покажи')
        clear_before_show = bool(
            self.settings_data.get('console_clear_before_show', True)
        )

        if is_show and clear_before_show:
            self.clear_output()

        self.console_output.config(state=tk.NORMAL)
        if not is_show or not clear_before_show:
            # Эхо команды — только если НЕ чистим под показ.
            self.console_output.insert(tk.END, f'> {command}\n')
        # Если чистим и это показ — эхо не пишем, чтобы листинг был чистым.

        try:
            result = self.agent.execute(command)
            self.console_output.insert(tk.END, f'{result}\n\n')
        except Exception as e:
            self.console_output.insert(tk.END, f'ОШИБКА: {e}\n\n')

        if is_show:
            # Листинг: прокрутить в начало, курсор — в начало.
            self.console_output.mark_set(tk.INSERT, '1.0')
            self.console_output.see('1.0')
            self.console_output.yview_moveto(0)
        else:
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
            '  Ctrl+F — поиск\n'
            '  F3 — далее, Shift+F3 — ранее\n'
            '  Ctrl+F5 — перезапуск программы\n'
            '  Escape — закрыть поиск\n\n'
            '------------------------------\n'
            'По вопросам Pro-версии и поддержки:\n'
            'ВКонтакте: https://vk.ru/id171455168\n'
            'Email: wkirvara@gmail.com'
        )

    # ==================== Перезапуск ====================

    def _on_restart(self):
        """Перезапустить приложение по Ctrl+F5.

        Перед рестартом — барьер синтаксиса для активного dirty-буфера.
        Если битый — окно ошибок, рестарт прерван, state не сохраняется.
        Если чисто — сохраняем буфер на диск, собираем RestartState,
        store.save, release_lock, root.destroy, launcher.restart.
        """
        from core.restart import store
        from core.restart.launcher import restart
        from ui.widgets.error_list_dialog import show_error_list

        panel = getattr(self, 'editor_panel', None)
        controller = getattr(self, 'editor_controller', None)

        # 1. Барьер синтаксиса для активного dirty-буфера
        if panel is not None and controller is not None and panel.is_modified():
            issues = controller._syntax_errors()
            if issues:
                show_error_list(
                    self.root,
                    'Перезапуск невозможен',
                    'Обнаружены синтаксические ошибки, перезапуск в '
                    'данный момент невозможен. Исправьте синтаксис '
                    'в указанных файлах и повторите попытку.',
                    list(issues),
                )
                return
            # Чисто — сохранить активный буфер на диск
            ok, err = panel.save_to_disk()
            if not ok:
                show_error_list(
                    self.root,
                    'Перезапуск невозможен',
                    f'Не удалось сохранить файл: {err}',
                    [],
                )
                return

        # 2. Собрать state
        state = self._collect_restart_state()

        # 3. Сохранить state
        try:
            store.save(state)
        except OSError as e:
            # Не блокируем рестарт — просто не восстановим контекст
            self.notify(f'restart: state не сохранён: {e}', kind='error')

        # 3.5 Освободить lock, чтобы новый процесс взял его заново
        try:
            release_lock(self.project_root)
        except Exception:
            pass

        # 4. Уничтожить окно и перезапустить
        self.root.destroy()
        restart()

    def _collect_restart_state(self):
        """Собрать RestartState из текущего состояния GUI."""
        from core.restart.state import RestartState

        panel = getattr(self, 'editor_panel', None)
        notebook = getattr(self, 'notebook', None)
        root = getattr(self, 'root', None)

        active_file_rel = None
        cursor_index = None
        yaml_meta = None
        if panel is not None and panel.get_full_path():
            active_file_rel = panel.get_rel_path()
            try:
                cursor_index = panel.text.index('insert')
            except Exception:
                cursor_index = None
            yaml_meta = panel.get_yaml_meta() or None

        active_tab_index = 0
        if notebook is not None:
            try:
                active_tab_index = notebook.index(notebook.select())
            except Exception:
                active_tab_index = 0

        geometry = None
        if root is not None:
            try:
                geometry = root.geometry()
            except Exception:
                geometry = None

        return RestartState(
            active_file_rel=active_file_rel,
            cursor_index=cursor_index,
            yaml_meta=yaml_meta,
            active_tab_index=active_tab_index,
            geometry=geometry,
        )

    def _apply_restart_state(self, state) -> None:
        """Применить RestartState после старта: геометрия, вкладка, файл, курсор."""
        # Геометрия
        if state.geometry:
            try:
                self.root.geometry(state.geometry)
            except Exception:
                pass

        # Активная вкладка
        if self.notebook is not None:
            try:
                self.notebook.select(state.active_tab_index)
            except Exception:
                pass

        # Активный файл + курсор
        if state.active_file_rel:
            panel = getattr(self, 'editor_panel', None)
            controller = getattr(self, 'editor_controller', None)
            if panel is not None and controller is not None:
                full_path = str(self.project_root / state.active_file_rel)
                try:
                    controller.enter(full_path, state.active_file_rel)
                except Exception:
                    return
                if state.cursor_index:
                    try:
                        panel.text.mark_set('insert', state.cursor_index)
                        panel.text.see(state.cursor_index)
                    except Exception:
                        pass

    # ==================== Закрытие ====================

    def on_closing(self):
        """Закрытие окна.

        Логика:
        1. Отменить таймер архивации.
        2. Если archive_on_close=False — закрываемся сразу.
        3. Если archive_on_close_ask=True — диалог
           [Архивировать] [Выход без архивации] [Отмена].
        4. Иначе — архивируем молча.
        5. «Архивировать» — синхронный do_archive_once, потом закрытие.
        6. При syntax/pc/cloud — F-диалог, «Отмена» отменяет закрытие.
        """
        if self._archive_timer_id is not None:
            try:
                self.root.after_cancel(self._archive_timer_id)
            except Exception:
                pass
            self._archive_timer_id = None

        if not self.settings_data.get('archive_on_close', True):
            self.root.destroy()
            return

        ask = self.settings_data.get('archive_on_close_ask', True)

        if ask:
            answer = self._show_close_archive_dialog()
            if answer == 'cancel':
                self._schedule_archive_tick()
                return
            if answer == 'exit_no_archive':
                self.root.destroy()
                return

        if not self._archive_on_close_now():
            self._schedule_archive_tick()
            return

        self.root.destroy()

    def _archive_on_close_now(self) -> bool:
        """Синхронная архивация при закрытии.

        Возвращает True, если можно закрываться; False — отмена
        закрытия (F-диалог: пользователь выбрал «Исправить»/«Отмена»).
        """
        from tkinter import messagebox
        from core.archive import ArchiveReason
        from core.archive_flow import do_archive_once

        project_root = self.agent.cwd or ''
        settings_snapshot = dict(self.settings_data)

        try:
            result = do_archive_once(
                project_root,
                settings_snapshot,
                ArchiveReason.CLOSE,
            )
        except Exception as e:
            try:
                messagebox.showerror(
                    'Ошибка архивации при закрытии',
                    f'Не удалось создать архив: {e}',
                )
            except Exception:
                pass
            return False

        # P1: барьер синтаксиса — F-диалог «Исправить / Выйти без архива»
        if result.stage == 'syntax':
            answer = self._show_close_syntax_dialog(result.issues or [])
            return answer == 'exit'

        if result.stage == 'empty':
            return True

        if result.stage == 'pc':
            return self._show_close_error_dialog(
                'Архив не создан',
                result.pc_message or 'Не удалось создать архив.',
            )
        if result.stage == 'cloud':
            return self._show_close_error_dialog(
                'Облако недоступно',
                'Архив создан на диске, но не скопирован в облако.\n'
                f'Путь: {result.archive_path}\n'
                + (result.cloud_message or ''),
            )

        # done — молча (A: успех при закрытии без окна)
        return True

    def _show_close_syntax_dialog(self, issues) -> str:
        """F-диалог при закрытии: syntax-ошибки.

        Возвращает 'exit' (выйти без архива) или 'fix' (отмена закрытия).
        """
        from tkinter import messagebox
        from ui.widgets.error_list_format import format_issues_for_dialog

        root = self.agent.cwd or ''
        lines = format_issues_for_dialog(issues, root)
        body = (
            'Обнаружены синтаксические ошибки, архив не создан.\n'
            'Исправьте синтаксис и повторите попытку.\n\n'
            + '\n'.join(lines[:10])
        )
        if len(lines) > 10:
            body += f'\n…и ещё {len(lines) - 10}'

        return 'exit' if messagebox.askyesno(
            'Архив не создан',
            body + '\n\nВсё равно выйти?',
        ) else 'fix'

    def _show_close_error_dialog(self, title: str, message: str) -> bool:
        """F-диалог при закрытии: pc/cloud. True = выйти, False = отмена."""
        from tkinter import messagebox
        return messagebox.askyesno(
            title,
            message + '\n\nВсё равно выйти?',
        )

    def _show_close_archive_dialog(self):
        """Диалог при закрытии: Архивировать / Выход без архивации / Отмена.

        Возвращает: 'archive' | 'exit_no_archive' | 'cancel'.
        """
        dialog = tk.Toplevel(self.root)
        dialog.title('Закрытие')
        dialog.geometry('480x200')
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg='#ecf0f1')

        result = {'answer': 'cancel'}

        tk.Label(
            dialog,
            text='Создать архив изменений перед выходом?',
            font=('Segoe UI', 11, 'bold'),
            bg='#ecf0f1',
            fg='#2c3e50',
        ).pack(pady=(25, 20))

        btn_frame = tk.Frame(dialog, bg='#ecf0f1')
        btn_frame.pack(pady=10)

        def close(answer):
            result['answer'] = answer
            dialog.destroy()

        tk.Button(
            btn_frame,
            text='Архивировать',
            command=lambda: close('archive'),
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
            text='Выход без архивации',
            command=lambda: close('exit_no_archive'),
            bg='#95a5a6',
            fg='white',
            font=('Segoe UI', 10),
            padx=20, pady=5,
            bd=0,
            cursor='hand2',
            activebackground='#7f8c8d',
            activeforeground='white',
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            btn_frame,
            text='Отмена',
            command=lambda: close('cancel'),
            bg='#3498db',
            fg='white',
            font=('Segoe UI', 10),
            padx=20, pady=5,
            bd=0,
            cursor='hand2',
            activebackground='#2980b9',
            activeforeground='white',
        ).pack(side=tk.LEFT, padx=5)

        dialog.protocol('WM_DELETE_WINDOW', lambda: close('cancel'))
        dialog.bind('<Return>', lambda e: close('archive'))
        dialog.bind('<Escape>', lambda e: close('cancel'))

        dialog.wait_window()
        return result['answer']


def _try_restore_state(app) -> None:
    """Попробовать восстановить состояние после рестарта."""
    try:
        from core.restart import store
        state = store.consume()
    except Exception:
        return
    if state is None:
        return
    try:
        app._apply_restart_state(state)
    except Exception:
        pass


def run_gui(agent):
    """Запустить GUI."""
    root = tk.Tk()
    app = NearlyGitAgentGUI(root, agent)
    _try_restore_state(app)
    root.mainloop()