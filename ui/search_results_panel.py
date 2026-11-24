"""Панель результатов каскадного поиска по проекту."""

import tkinter as tk


class SearchResultsPanel(tk.Toplevel):
    """Окно со списком вхождений запроса по файлам проекта."""

    def __init__(self, master, on_open=None):
        super().__init__(master)
        self.title('Каскадный поиск')
        self.configure(bg='#19232d')
        self.resizable(True, True)
        self.transient(master)
        self.geometry('760x420')

        self._on_open = on_open
        self._matches = []

        self._header = tk.Label(
            self, text='Каскадный поиск', bg='#19232d',
            fg='#d0d0d0', anchor='w', padx=8, pady=4)
        self._header.pack(fill=tk.X)

        frame = tk.Frame(self, bg='#19232d')
        frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self._listbox = tk.Listbox(
            frame, bg='#19232d', fg='#d0d0d0',
            selectbackground='#2d4a6b', selectforeground='#ffffff',
            activestyle='none')
        scroll = tk.Scrollbar(frame, command=self._listbox.yview)
        self._listbox.config(yscrollcommand=scroll.set)
        self._listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._status = tk.Label(
            self, text='', bg='#19232d', fg='#8a8a8a',
            anchor='w', padx=8, pady=4)
        self._status.pack(fill=tk.X)

        self._ctx_menu = tk.Menu(self, tearoff=0, bg='#2b2b2b', fg='#d0d0d0',
            activebackground='#2d4a6b', activeforeground='#ffffff')
        self._ctx_menu.add_command(label='Выделить всё', command=self._on_select_all)
        self._ctx_menu.add_command(label='Копировать выделенное', command=self._on_copy_selected)
        self._ctx_menu.add_command(label='Копировать путь файла', command=self._on_copy_path)
        for _w in (self, self._listbox):
            _w.bind('<Button-3>', self._show_context_menu)
        self._listbox.bind('<Double-Button-1>', self._open_selected)
        self._listbox.bind('<Return>', self._open_selected)
        self.bind('<Escape>', self._on_escape)
        self.protocol('WM_DELETE_WINDOW', self.close)

    def update_results(self, matches, query):
        """Заполнить список результатами поиска."""
        self._matches = list(matches)
        self._listbox.delete(0, tk.END)
        self.title(f'Каскадный поиск: "{query}"')
        if not self._matches:
            self._listbox.insert(
                tk.END, f'Ничего не найдено по запросу "{query}"')
            self._status.config(text='0 вхождений')
            return
        for m in self._matches:
            path = m.get('path', '')
            line = m.get('line', '')
            text = m.get('text', '')
            self._listbox.insert(tk.END, f'{path}:{line}: {text}')
        self._status.config(
            text=f'Найдено вхождений: {len(self._matches)}. '
                 'Двойной клик или Enter — перейти.')

    def set_on_open(self, callback):
        """Задать обработчик перехода к файлу: callback(path, line)."""
        self._on_open = callback

    def _open_selected(self, event=None):
        sel = self._listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        if idx >= len(self._matches):
            return None
        m = self._matches[idx]
        if self._on_open is None:
            self.clipboard_clear()
            self.clipboard_append(m.get('path', ''))
            self._status.config(text='Путь скопирован в буфер обмена')
            return None
        self._on_open(m.get('path', ''), m.get('line', 1))
        return None

    def _show_context_menu(self, event=None):
        # ПКМ: показать контекстное меню в точке клика.
        try:
            self._ctx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._ctx_menu.grab_release()
        return 'break'

    def _on_copy_path(self, event=None):
        # Копировать только путь файла первой выделенной строки.
        sel = self._listbox.curselection()
        if not sel:
            return 'break'
        idx = sel[0]
        if idx < len(self._matches):
            self.clipboard_clear()
            self.clipboard_append(self._matches[idx].get('path', ''))
            self._status.config(text='Путь скопирован в буфер обмена')
        return 'break'

    def _on_select_all(self, event=None):
        # Выделить все строки списка.
        self._listbox.select_set(0, tk.END)
        self._listbox.activate(0)
        return 'break'

    def _on_copy_selected(self, event=None):
        # Копировать выделенные строки как есть (путь:строка: текст).
        sel = self._listbox.curselection()
        if not sel:
            return 'break'
        lines = [self._listbox.get(i) for i in sel]
        self.clipboard_clear()
        self.clipboard_append(chr(10).join(lines))
        self._status.config(text=f'Скопировано строк: {len(sel)}')
        return 'break'

    def _on_escape(self, event=None):
        self.close()
        return None

    def close(self):
        try:
            self.destroy()
        except tk.TclError:
            pass
