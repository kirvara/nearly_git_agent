"""Поиск в файле и каскадный поиск по проекту."""

import os

import tkinter as tk


class SearchMixin:
    """Поиск по файлу, переход на строку, каскад по проекту."""

    def toggle_search(self, show=None):
        """Показать/скрыть панель поиска."""
        if not hasattr(self, '_search_visible'):
            self._search_visible = False
        if show is None:
            show = not self._search_visible
        self._search_visible = show
        if show:
            self._toolbar.show_search()
        else:
            self._toolbar.hide_search()

    def search_next(self):
        """Найти следующее вхождение."""
        query = self._toolbar.get_search_query()
        if not query:
            return

        self._panel.text.tag_remove('find_all', '1.0', tk.END)
        self._panel.text.tag_remove('find_current', '1.0', tk.END)

        start = '1.0'
        count = 0
        first_pos = None

        while True:
            pos = self._panel.text.search(
                query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f'{pos}+{len(query)}c'
            self._panel.text.tag_add('find_all', pos, end)

            if first_pos is None:
                first_pos = pos
            count += 1
            start = end

        if count == 0:
            self._status.show_text(f'Не найдено: "{query}"')
            self._cascade_fallback(query)
            return

        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(
            query, insert_pos, stopindex=tk.END, nocase=True)
        if not pos:
            pos = first_pos

        end = f'{pos}+{len(query)}c'
        self._panel.text.tag_add('find_current', pos, end)
        self._panel.text.mark_set(tk.INSERT, end)
        self._panel.text.see(pos)
        self._status.show_text(f'Найдено: {count} вхождений "{query}"')

    def search_prev(self):
        """Найти предыдущее вхождение."""
        query = self._toolbar.get_search_query()
        if not query:
            return

        self._panel.text.tag_remove('find_all', '1.0', tk.END)
        self._panel.text.tag_remove('find_current', '1.0', tk.END)

        start = '1.0'
        count = 0
        last_pos = None

        while True:
            pos = self._panel.text.search(
                query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f'{pos}+{len(query)}c'
            self._panel.text.tag_add('find_all', pos, end)
            last_pos = pos
            count += 1
            start = end

        if count == 0:
            self._status.show_text(f'Не найдено: "{query}"')
            self._cascade_fallback(query)
            return

        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(
            query, insert_pos, stopindex='1.0', backwards=True,
            nocase=True)
        if not pos:
            pos = last_pos

        end = f'{pos}+{len(query)}c'
        self._panel.text.tag_add('find_current', pos, end)
        self._panel.text.mark_set(tk.INSERT, pos)
        self._panel.text.see(pos)
        self._status.show_text(f'Найдено: {count} вхождений "{query}"')

    def _on_text_click(self, event=None):
        """ЛКМ по тексту: снять подсветку найденного,
        поле «Поиск» не трогать."""
        try:
            text = self._panel.text
            text.tag_remove('find_all', '1.0', tk.END)
            text.tag_remove('find_current', '1.0', tk.END)
        except tk.TclError as e:
            print(f"Не удалось снять подсветку поиска: {e}")

    def go_to_line(self):
        """Перейти на указанную строку."""
        line_str = self._toolbar.get_line_number()
        if not line_str:
            return

        try:
            line_num = int(line_str)
            if line_num < 1:
                raise ValueError
        except ValueError:
            self._status.show_error('Неверный номер строки')
            return

        total_lines = int(
            self._panel.text.index('end-1c').split('.')[0])
        line_num = min(line_num, total_lines)

        target_index = f'{line_num}.0'
        self._panel.text.mark_set(tk.INSERT, target_index)
        self._panel.text.see(target_index)
        self._panel.text.focus_set()
        self._update_position()
        self._status.show_text(f'Переход на строку {line_num}')

    def _cascade_fallback(self, query):
        """Уровень 1: слово в текущем файле не найдено — ищем
        по проекту."""
        try:
            from core.search_cascade import search_project
            from ui.search_results_panel import SearchResultsPanel
        except ImportError as e:
            print(f"Каскадный поиск недоступен: {e}")
            return

        full_path = self._panel.get_full_path()
        matches = search_project(
            query, self._project_root(), skip_path=full_path)

        # Панель переиспользуем: next и prev не плодят окон.
        panel = getattr(self, '_cascade_panel', None)
        if panel is not None and panel.winfo_exists():
            panel.update_results(matches, query)
        else:
            panel = SearchResultsPanel(self._gui.root)
            panel.update_results(matches, query)
            self._cascade_panel = panel
        panel.set_on_open(self._open_cascade_result)

        if matches:
            self._status.show_text(
                f'Найдено {len(matches)} вхождений "{query}"')
        # Если пусто — статус уже сказал 'Не найдено: "..."' до вызова,
        # не перебиваем его.

    def _open_cascade_result(self, path, line):
        # Открывает файл из результатов каскадного поиска на нужной строке.
        try:
            line_num = int(line)
        except (TypeError, ValueError):
            line_num = 1
        try:
            rel = os.path.relpath(path, self._project_root())
        except ValueError:
            rel = path
        self.enter(path, rel)
        try:
            self._gui.notebook.select(self._gui.tab_editor)
        except (AttributeError, tk.TclError) as e:
            print(f'Не удалось переключить вкладку редактора: {e}')
            return
        total_lines = int(self._panel.text.index('end-1c').split('.')[0])
        line_num = max(1, min(line_num, total_lines))
        target_index = f'{line_num}.0'
        self._panel.text.mark_set(tk.INSERT, target_index)
        self._panel.text.see(target_index)
        self._panel.text.focus_set()
        self._update_position()
        self._status.show_text(f'Открыт {rel}, строка {line_num}')

    def _project_root(self) -> str:
        """Корень проекта для каскадного поиска."""
        from core.settings import get_default_root
        root = get_default_root()
        if root and os.path.isdir(root):
            return root
        # _DEFAULT_ROOT не задан — берём папку NGA: выше core/ на шаг
        from core import settings as _settings
        return os.path.dirname(os.path.dirname(
            os.path.abspath(_settings.__file__)))
