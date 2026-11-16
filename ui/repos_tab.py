# -*- coding: utf-8 -*-
"""Вкладка «Проекты» — переключение между репозиториями NGA."""

import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import projects as P


class ReposTab(ttk.Frame):
    def __init__(self, parent, agent, is_pro_status=False):
        super().__init__(parent, padding=5)
        self.agent = agent
        self.is_pro_status = is_pro_status
        
        # Где мы РАБОТАЕМ сейчас
        self.current_cwd = os.path.abspath(agent.cwd)
        
        # Где лежит КОД NGA (всегда папка nearly_git_agent)
        self.nga_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.registry = P.load(self.nga_root)
        
        self._build_ui()
        self.refresh_registry()

    def _build_ui(self):
        top_frame = ttk.Frame(self)
        top_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(top_frame, text="Обновить список", 
                   command=self.refresh_registry).pack(side=tk.LEFT)
        ttk.Button(top_frame, text="Добавить...", 
                   command=self.add_project).pack(side=tk.LEFT, padx=5)
        ttk.Button(top_frame, text="Убрать из списка", 
                   command=self.remove_project).pack(side=tk.LEFT, padx=5)
        
        self.info_label = ttk.Label(top_frame, text="", foreground="gray")
        self.info_label.pack(side=tk.LEFT, padx=10)

        cols = ("name", "path", "status")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("name", text="Проект")
        self.tree.heading("path", text="Путь")
        self.tree.heading("status", text="Статус")
        
        self.tree.column("name", width=200, anchor=tk.W)
        self.tree.column("path", width=300, anchor=tk.W)
        self.tree.column("status", width=100, anchor=tk.CENTER)
        
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<Double-1>", self._on_double_click)
        
        # --- Настройка стилей для подсветки ---
        self.tree.tag_configure('current', background='#3498db', foreground='white')
        self.tree.tag_configure('active', background='#2ecc71', foreground='black')
        self.tree.tag_configure('nga', background='#95a5a6', foreground='white')

    def refresh_list(self):
        """Обновляет дерево из текущего загруженного реестра."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Сортировка: сначала текущий, потом по алфавиту
        def sort_key(p):
            abs_p = os.path.normpath(p.abs_path(self.nga_root))
            is_current = (abs_p == os.path.normpath(self.current_cwd))
            return (not is_current, p.name)
            
        sorted_projects = sorted(self.registry.projects, key=sort_key)
            
        for proj in sorted_projects:
            abs_path = os.path.normpath(proj.abs_path(self.nga_root))
            is_current = (abs_path == os.path.normpath(self.current_cwd))
            
            # Определяем статус и тег для подсветки
            tags = []
            if is_current:
                status = "текущий"
                tags.append('current')
            elif proj.is_root:
                status = "NGA"
                tags.append('nga')
            else:
                status = "активный"
                tags.append('active')
                
            self.tree.insert("", tk.END, values=(proj.name, abs_path, status), tags=tuple(tags))

    def refresh_registry(self):
        """Автоскан + сохранение в projects.json."""
        try:
            before_count = len(self.registry.projects)
            found = P.scan(self.nga_root)
            self.registry = P.merge(self.nga_root, self.registry, found)
            P.save(self.nga_root, self.registry)
            # Архивируем ТОЛЬКО если merge реально добавил новые проекты
            if len(self.registry.projects) > before_count:
                P.archive_registry(self.nga_root)
            self.refresh_list()
            self.info_label.config(text=f"Найдено проектов: {len(found)}", foreground="gray")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось обновить реестр:\n{e}")

    def add_project(self):
        """Ручное добавление проекта по кнопке."""
        # Проверка на Pro-версию (используем переданный статус)
        if not self.is_pro_status: 
            self.info_label.config(
                text="Добавление проектов доступно только в Pro-версии.",
                foreground="#e67e22"
            )
            return

        # Запрашиваем папку у пользователя
        directory = filedialog.askdirectory(
            title="Выберите папку проекта (с .git)",
            initialdir=os.path.dirname(self.nga_root)
        )
        if not directory:
            return

        try:
            P.add(self.nga_root, self.registry, name=None, path=directory)
        except P.ProjectNoGitError as e:
            if not messagebox.askyesno(
                "Нет папки .git",
                f"{e}\n\n"
                f"Создать папку .git (пустую) и добавить проект?"
            ):
                return
            if not P.ensure_git_dir(directory):
                messagebox.showerror(
                    "Ошибка",
                    f"Не удалось создать .git в:\n{directory}"
                )
                return
            try:
                P.add(self.nga_root, self.registry, name=None, path=directory)
            except ValueError as e2:
                messagebox.showwarning("Не удалось добавить", str(e2))
                return
        except ValueError as e:
            messagebox.showwarning("Не удалось добавить", str(e))
            return

        try:
            P.save(self.nga_root, self.registry)
            self.refresh_list()
            self.info_label.config(text=f"Добавлен: {os.path.basename(directory)}", foreground="gray")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить: {e}")

    def remove_project(self):
        """Убрать проект из списка в корзину (папка на диске не трогается)."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Информация", "Выберите проект в списке.")
            return
            
        item = self.tree.item(selection[0])
        name = item["values"][0]
        status = item["values"][2]
        
        if status == "текущий":
            messagebox.showinfo("Информация", "Нельзя убрать текущий проект.")
            return
            
        if not messagebox.askyesno(
            "В корзину", 
            f"Убрать «{name}» из списка в корзину?\n\n"
            f"Папка проекта на диске останется,\n"
            f"запись можно восстановить через меню «Правка»."
        ):
            return
            
        entry = P.trash_project(self.nga_root, self.registry, name)
        if entry is not None:
            self.refresh_list()
            self.info_label.config(text=f"В корзине: {name}", foreground="gray")
        else:
            messagebox.showerror("Ошибка", "Не удалось убрать проект в корзину.")

    # -----------------------------------------------------------------------
    # Корзина (вызывается из главного меню «Правка»)
    # -----------------------------------------------------------------------

    def has_trash(self) -> bool:
        """Есть ли записи в корзине (запрос к Core для состояния меню)."""
        return len(P.load_trash(self.nga_root)) > 0

    def restore_from_trash(self):
        """Диалог: выбрать из корзины и восстановить."""
        self._trash_dialog(mode="restore")

    def purge_from_trash(self):
        """Диалог: выбрать из корзины и удалить окончательно."""
        self._trash_dialog(mode="purge")

    def purge_missing_folders(self):
        """Удалить из корзины все записи, у которых нет папки на диске."""
        trash = P.load_trash(self.nga_root)
        if not trash:
            messagebox.showinfo("Корзина", "Корзина пуста.")
            return
            
        missing = [
            it for it in trash 
            if not (it.original_abs_path and os.path.isdir(it.original_abs_path))
        ]
        
        if not missing:
            messagebox.showinfo("Корзина", "Мусора нет: у всех записей в корзине папки на месте.")
            return
            
        names = "\n".join(f"— {it.project.name}" for it in missing)
        if not messagebox.askyesno(
            "Очистить мусор",
            f"Удалить из корзины {len(missing)} записей, у которых нет папки на диске?\n\n"
            f"{names}"
        ):
            return
            
        removed = P.purge_missing_folders(self.nga_root)
        self.info_label.config(text=f"Очищено записей: {removed}", foreground="gray")
        messagebox.showinfo("Корзина", f"Удалено {removed} записей без папок.")

    def _trash_dialog(self, mode: str):
        trash = P.load_trash(self.nga_root)
        if not trash:
            messagebox.showinfo("Корзина", "Корзина пуста.")
            return

        title = "Восстановить из корзины" if mode == "restore" else "Удалить окончательно"
        prompt = ("Выберите проект для восстановления:" if mode == "restore"
                  else "Выберите проект, чтобы удалить запись из корзины.\n"
                       "(Папка на диске останется.)")

        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self.winfo_toplevel())
        dlg.resizable(False, False)

        tk.Label(dlg, text=prompt, justify="left").pack(padx=10, pady=(10, 4), anchor="w")

        lb = tk.Listbox(dlg, width=70, height=min(12, max(3, len(trash))))
        lb.pack(padx=10, pady=4, fill=tk.BOTH, expand=True)
        for it in trash:
            exists = os.path.isdir(it.original_abs_path) if it.original_abs_path else False
            mark = "" if exists else "  (папка не найдена)"
            lb.insert(tk.END, f"{it.project.name}  —  {it.trashed_at}{mark}")
        lb.selection_set(0)
        lb.focus_set()

        result = {"value": None}

        def on_ok():
            sel = lb.curselection()
            if sel:
                result["value"] = trash[sel[0]]
            dlg.destroy()

        def cancel(_=None):
            dlg.destroy()

        btns = tk.Frame(dlg)
        btns.pack(pady=(4, 10))
        label_ok = "Восстановить" if mode == "restore" else "Удалить окончательно"
        tk.Button(btns, text=label_ok, command=on_ok).pack(side="left", padx=4)
        tk.Button(btns, text="Отмена", command=cancel).pack(side="left", padx=4)

        dlg.bind("<Return>", lambda e: on_ok())
        dlg.bind("<Escape>", cancel)
        dlg.grab_set()
        self.wait_window(dlg)

        entry = result["value"]
        if entry is None:
            return

        if mode == "restore":
            ok_flag, msg = P.restore_project(self.nga_root, self.registry, entry.project.name)
            if ok_flag:
                self.refresh_list()
                self.info_label.config(text=f"Восстановлен: {entry.project.name}", foreground="gray")
                messagebox.showinfo("Корзина", msg)
            else:
                messagebox.showwarning("Корзина", msg)
        else:
            if not messagebox.askyesno(
                "Удалить окончательно",
                f"Удалить запись «{entry.project.name}» из корзины?\n\n"
                f"Папка проекта на диске останется."
            ):
                return
            if P.purge_trashed(self.nga_root, entry.project.name):
                self.info_label.config(text=f"Удалено из корзины: {entry.project.name}", foreground="gray")
                messagebox.showinfo("Корзина",
                                    f"Запись «{entry.project.name}» удалена из корзины.")
            else:
                messagebox.showerror("Ошибка", "Не удалось удалить запись из корзины.")

    def _on_double_click(self, event):
        selection = self.tree.selection()
        if not selection:
            return
            
        item = self.tree.item(selection[0])
        values = item["values"]
        name = values[0]
        abs_path = values[1]
        status = values[2]
        
        if status == "текущий":
            messagebox.showinfo("Информация", "Этот проект уже открыт.")
            return
            
        if not messagebox.askyesno("Переключение проекта", 
                                   f"Переключиться на проект «{name}»?\n"
                                   f"Текущее окно NGA закроется."):
            return
            
        self._restart_with_cwd(abs_path)

    def _save_last_project(self, target_cwd):
        """Запомнить последний проект в .last_project (для батника).

        Файл лежит в корне NGA, в git не коммитится (.gitignore).
        Если записать не удалось — не критично, батник запустит NGA
        как обычно (без --cwd).
        """
        try:
            path = os.path.join(self.nga_root, '.last_project')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(target_cwd)
        except OSError:
            pass


    def _restart_with_cwd(self, target_cwd):
        """Запускает новый экземпляр NGA с --cwd и закрывает текущий."""
        self._save_last_project(target_cwd)
        main_script = os.path.join(self.nga_root, "main.py")
        
        if not os.path.isfile(main_script):
            messagebox.showerror("Ошибка", f"Не найден файл запуска: {main_script}")
            return

        cmd = [sys.executable, main_script, "--gui", "--cwd", target_cwd]
        
        try:
            if sys.platform == "win32":
                subprocess.Popen(cmd, cwd=self.nga_root, 
                                 creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            else:
                subprocess.Popen(cmd, cwd=self.nga_root, start_new_session=True)
        except Exception as e:
            messagebox.showerror("Ошибка запуска", f"Не удалось запустить NGA:\n{e}")
            return

        root = self.winfo_toplevel()
        root.destroy()

def _registry_signature(registry) -> frozenset:
    """Набор (name, path, is_root) — для определения содержательных изменений."""
    return frozenset(
        (p.name, p.path, p.is_root) for p in registry.projects
    )