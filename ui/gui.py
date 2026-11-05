# -*- coding: utf-8 -*-
"""
Графический интерфейс NearlyGitAgent (Tkinter).

Главное окно с вкладками:
- Консоль — ввод команд (вынесена в ui/console_ui/)
- Тесты — запуск тестов
- Git — git-операции
- Файлы — работа с файлами
- Настройки — параметры

Горячие клавиши (английская раскладка):
  Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+A, Ctrl+F, F3, Shift+F3, Escape
  Ctrl+F5 — перезапуск программы (с восстановлением контекста)
Индикатор раскладки показывает текущий язык ввода (ENG/РУС).

Таймер архивации (вынесен в ui/archive_tick.py).
Закрытие окна (вынесено в ui/close_ui.py).
Меню (вынесено в ui/menu.py).
Рестарт (вынесен в ui/restart_ui.py).
"""

import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

from ui.layout import get_keyboard_layout, attach_layout_indicator
from core import settings as app_settings
from core import journal as app_journal
from core.licensing import is_pro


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

        # Состояние таймера архивации (используется в ui/archive_tick.py).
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

        app_settings.set_default_root(self.agent.cwd)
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

    # ==================== Таймер архивации (делегаты в ui/archive_tick.py) ====================

    def _schedule_archive_tick(self):
        from ui.archive_tick import schedule_archive_tick
        return schedule_archive_tick(self)

    def _archive_tick(self):
        from ui.archive_tick import archive_tick
        return archive_tick(self)

    def _show_archive_timer_dialog(self, minutes_since):
        from ui.archive_tick import show_archive_timer_dialog
        return show_archive_timer_dialog(self, minutes_since)

    # ==================== Меню (делегаты в ui/menu.py) ====================

    def create_menu(self):
        from ui.menu import create_menu
        return create_menu(self)

    def update_menu_state(self):
        """Обновляет состояние главного меню (вызывается из редактора)."""
        try:
            from ui.menu import _update_edit_menu_state
            if hasattr(self, '_edit_menu'):
                _update_edit_menu_state(self, self._edit_menu)
        except Exception:
            pass

    def _run_archive_from_menu(self):
        from ui.menu import run_archive_from_menu
        return run_archive_from_menu(self)

    def _run_full_archive_from_menu(self):
        from ui.menu import run_full_archive_from_menu
        return run_full_archive_from_menu(self)

    def create_notebook(self):
        """Создать вкладки."""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_console = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_console, text='Консоль')
        from ui.console_ui.tab import build_console_tab
        build_console_tab(self)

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

        self.tab_repos = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_repos, text='Проекты')
        from ui.repos_tab import ReposTab
        self.repos_ui = ReposTab(self.tab_repos, self.agent)
        self.repos_ui.pack(fill=tk.BOTH, expand=True)


        self.tab_settings = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(self.tab_settings, text='Настройки')
        from ui.settings_tab import build_settings_tab
        build_settings_tab(self)

        # При смене вкладки сбрасываем статус-бар в «Готов»,
        # чтобы надпись редактора («Редактирование: …») не залипала
        # на других вкладках.
        self.notebook.bind('<<NotebookTabChanged>>', self._on_tab_changed)

    def update_layout_indicator(self):
        """Обновить индикатор раскладки клавиатуры."""
        pass

    def _on_tab_changed(self, event=None):
        """Управление статус-баром при переключении вкладок."""
        try:
            current_widget = self.notebook.nametowidget(self.notebook.select())
            
            # 1. Если мы в Редакторе — не трогаем статус (редактор сам обновит)
            if current_widget == self.tab_editor:
                return
                
            # 2. Если мы на Файлах — восстанавливаем статус поиска
            if current_widget == self.tab_files and hasattr(self, 'files_tree_widget'):
                results = self.files_tree_widget._last_search_results
                query = self.files_tree_widget._search_query
                
                if not results and query:
                    self.status_bar.config(text='Не найдено')
                elif len(results) == 1:
                    self.status_bar.config(text=f'Найден: {results[0]}')
                elif len(results) > 1:
                    self.status_bar.config(text=f'Найдено совпадений: {len(results)}')
                else:
                    self.status_bar.config(text='Готов')
                return
                
            # 3. Для всех остальных вкладок — сбрасываем в "Готов"
            self.status_bar.config(text='Готов')
            
        except tk.TclError:
            pass

    # ==================== Консоль (делегаты в ui/console_ui/) ====================

    def scroll_to_top(self):
        from ui.console_ui.scroll import scroll_to_top
        return scroll_to_top(self)

    def scroll_to_bottom(self):
        from ui.console_ui.scroll import scroll_to_bottom
        return scroll_to_bottom(self)

    def show_find_panel(self):
        from ui.console_ui.find import show_find_panel
        return show_find_panel(self)

    def hide_find_panel(self):
        from ui.console_ui.find import hide_find_panel
        return hide_find_panel(self)

    def find_next(self):
        from ui.console_ui.find import find_next
        return find_next(self)

    def find_prev(self):
        from ui.console_ui.find import find_prev
        return find_prev(self)

    def show_input_menu(self, event):
        from ui.console_ui.clipboard import show_input_menu
        return show_input_menu(self, event)

    def show_output_menu(self, event):
        from ui.console_ui.clipboard import show_output_menu
        return show_output_menu(self, event)

    def paste_to_input(self):
        from ui.console_ui.clipboard import paste_to_input
        return paste_to_input(self)

    def copy_from_input(self):
        from ui.console_ui.clipboard import copy_from_input
        return copy_from_input(self)

    def cut_from_input(self):
        from ui.console_ui.clipboard import cut_from_input
        return cut_from_input(self)

    def select_all_input(self):
        from ui.console_ui.clipboard import select_all_input
        return select_all_input(self)

    def copy_from_output(self):
        from ui.console_ui.clipboard import copy_from_output
        return copy_from_output(self)

    def select_all_output(self):
        from ui.console_ui.clipboard import select_all_output
        return select_all_output(self)

    def clear_output(self):
        from ui.console_ui.clipboard import clear_output
        return clear_output(self)

    def execute_console_command(self):
        from ui.console_ui.execute import execute_console_command
        return execute_console_command(self)

    # ==================== Правка ====================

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

    def show_about(self):
        """О программе."""
        try:
            from core import version_store
            versions = version_store.load_versions(
                version_store.get_versions_path(self.project_root)
            )
            prog_ver = version_store.get_program_version(versions)
        except Exception:
            prog_ver = '—'

        messagebox.showinfo(
            'О программе',
            f'NearGitAgent v0.2 (внутренняя версия: {prog_ver})\n\n'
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

    # ==================== Перезапуск (делегаты в ui/restart_ui.py) ====================

    def _on_restart(self):
        from ui.restart_ui import on_restart
        return on_restart(self)

    def _collect_restart_state(self):
        from ui.restart_ui import collect_restart_state
        return collect_restart_state(self)

    def _apply_restart_state(self, state):
        from ui.restart_ui import apply_restart_state
        return apply_restart_state(self, state)

    # ==================== Закрытие (делегаты в ui/close_ui.py) ====================

    def on_closing(self):
        from ui.close_ui import on_closing
        return on_closing(self)

    def _archive_on_close_now(self):
        from ui.close_ui import archive_on_close_now
        return archive_on_close_now(self)

    def _show_close_syntax_dialog(self, issues):
        from ui.close_ui import show_close_syntax_dialog
        return show_close_syntax_dialog(self, issues)

    def _show_close_error_dialog(self, title, message):
        from ui.close_ui import show_close_error_dialog
        return show_close_error_dialog(self, title, message)

    def _show_close_archive_dialog(self):
        from ui.close_ui import show_close_archive_dialog
        return show_close_archive_dialog(self)


def run_gui(agent):
    """Запустить GUI."""
    root = tk.Tk()
    app = NearlyGitAgentGUI(root, agent)
    from ui.restart_ui import try_restore_state
    try_restore_state(app)
    root.mainloop()