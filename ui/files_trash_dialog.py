"""Диалог Корзины Хранилища NGA."""

import tkinter as tk
from tkinter import messagebox, ttk

from core.vault import VaultTrash


class TrashDialog(tk.Toplevel):
    """Список помеченных на удаление файлов с действиями."""

    def __init__(self, master, project_root, on_changed=None):
        super().__init__(master)
        self.title('Корзина')
        self.transient(master)
        self.geometry('640x420')

        self.trash = VaultTrash(project_root)
        self.on_changed = on_changed

        top = tk.Frame(self, bg='#2c3e50')
        top.pack(fill=tk.X)
        tk.Label(top, text='Файлы, помеченные на удаление:',
                 bg='#2c3e50', fg='white').pack(side=tk.LEFT, padx=10, pady=8)

        frame = tk.Frame(self)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 5))

        self.tree = ttk.Treeview(frame, columns=('path',), show='headings')
        self.tree.heading('path', text='Путь (относительно проекта)')
        self.tree.column('path', anchor='w')
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        btns = tk.Frame(self)
        btns.pack(fill=tk.X, padx=10, pady=(0, 10))
        tk.Button(btns, text='Восстановить',
                  command=self._restore).pack(side=tk.LEFT, padx=(0, 5))
        tk.Button(btns, text='Удалить навсегда',
                  command=self._purge).pack(side=tk.LEFT, padx=5)
        tk.Button(btns, text='Очистить корзину',
                  command=self._purge_all).pack(side=tk.LEFT, padx=5)
        tk.Button(btns, text='Закрыть',
                  command=self.destroy).pack(side=tk.RIGHT)

        self._fill()
        self.grab_set()

    def _fill(self):
        self.tree.delete(*self.tree.get_children())
        for path in self.trash.list_entries():
            self.tree.insert('', tk.END, values=(path,))

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('Корзина', 'Сначала выберите запись в списке.',
                                parent=self)
            return None
        return self.tree.item(sel[0], 'values')[0]

    def _restore(self):
        path = self._selected()
        if not path:
            return
        self.trash.restore(path)
        self._after_change(f'Восстановлен: {path}')

    def _purge(self):
        path = self._selected()
        if not path:
            return
        if not messagebox.askyesno(
                'Удалить навсегда',
                f'Удалить файл насовсем?\n\n{path}\n\nОтменить это будет нельзя.',
                parent=self):
            return
        ok, err = self.trash.purge(path)
        if not ok:
            messagebox.showerror('Ошибка', f'Не удалось удалить:\n{err}',
                                 parent=self)
            return
        self._after_change(f'Удалён навсегда: {path}')

    def _purge_all(self):
        entries = self.trash.list_entries()
        if not entries:
            return
        if not messagebox.askyesno(
                'Очистить корзину',
                f'Удалить насовсем все файлы ({len(entries)} шт.)?\n\n'
                'Отменить это будет нельзя.',
                parent=self):
            return
        removed, err = self.trash.purge_all()
        if err:
            messagebox.showerror('Ошибка', f'Не удалось удалить:\n{err}',
                                 parent=self)
        self._after_change(f'Удалено насовсем: {removed}')

    def _after_change(self, message):
        self._fill()
        if self.on_changed:
            self.on_changed()


def open_trash_dialog(master, project_root, on_changed=None):
    """Открыть диалог Корзины (один экземпляр)."""
    TrashDialog(master, project_root, on_changed=on_changed)
