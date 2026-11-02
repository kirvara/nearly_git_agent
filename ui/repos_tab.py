# -*- coding: utf-8 -*-
"""Вкладка «Проекты» — переключение между репозиториями NGA."""

import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from core import projects as P


class ReposTab(ttk.Frame):
    def __init__(self, parent, agent):
        super().__init__(parent, padding=5)
        self.agent = agent
        self.current_cwd = os.path.abspath(agent.cwd)  # Где мы РАБОТАЕМ сейчас
        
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
            
            # Помечаем текущий (где работаем) и добавляем инфу, если это сам NGA
            status = "текущий" if is_current else "активный"
            if proj.is_root and not is_current:
                status = "NGA"
                
            self.tree.insert("", tk.END, values=(proj.name, abs_path, status))

    def refresh_registry(self):
        """Автоскан + сохранение в projects.json."""
        try:
            before = _registry_signature(self.registry)
            found = P.scan(self.nga_root)
            self.registry = P.merge(self.nga_root, self.registry, found)
            P.save(self.nga_root, self.registry)
            after = _registry_signature(self.registry)
            if after != before:
                P.archive_registry(self.nga_root)
            self.refresh_list()
            self.info_label.config(text=f"Найдено проектов: {len(found)}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось обновить реестр:\n{e}")

    def add_project(self):
        """Ручное добавление проекта по кнопке."""
        directory = filedialog.askdirectory(
            title="Выберите папку проекта (с .git)",
            initialdir=os.path.dirname(self.nga_root)
        )
        if not directory:
            return
            
        try:
            P.add(self.nga_root, self.registry, name=None, path=directory)
            P.save(self.nga_root, self.registry)
            P.archive_registry(self.nga_root)
            self.refresh_list()
            self.info_label.config(text=f"Добавлен: {os.path.basename(directory)}")
        except ValueError as e:
            messagebox.showwarning("Не удалось добавить", str(e))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить: {e}")

    def remove_project(self):
        """Убрать проект из реестра (папка на диске не трогается)."""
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
            
        if not messagebox.askyesno("Удаление", 
                                   f"Убрать «{name}» из реестра?\n"
                                   f"(Папка на диске останется)"):
            return
            
        if P.remove(self.registry, name):
            P.save(self.nga_root, self.registry)
            P.archive_registry(self.nga_root)
            self.refresh_list()
            self.info_label.config(text=f"Удален: {name}")
        else:
            messagebox.showerror("Ошибка", "Не удалось удалить проект из реестра.")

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

    def _restart_with_cwd(self, target_cwd):
        """Запускает новый экземпляр NGA с --cwd и закрывает текущий."""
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