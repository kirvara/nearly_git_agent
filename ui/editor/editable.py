# -*- coding: utf-8 -*-
"""Сборщик режима редактирования для вкладки «Редактор»."""

import tkinter as tk
from tkinter import messagebox


class EditableController:
    """Сборщик режима редактирования."""

    def __init__(self, toolbar, panel, status, gui):
        self._toolbar = toolbar
        self._panel = panel
        self._status = status
        self._gui = gui
        self._wired = False

    # ------------------------------------------------------------------
    # Подключение
    # ------------------------------------------------------------------

    def wire(self):
        if self._wired:
            return
        self._wired = True

        self._toolbar.btn_save.config(command=self.save)
        self._toolbar.btn_undo.config(command=self.undo)
        self._toolbar.btn_close.config(command=self.exit)

        self._panel.set_on_modified_change(self._on_modified_change)
        self._update_buttons()

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def enter(self, full_path, rel_path):
        self._panel.show_file(full_path, rel_path)
        
        # Читаем настройку из GUI (по умолчанию False — можно редактировать)
        is_readonly = self._gui.settings_data.get('editor_read_only', False)
        
        # Если настройка включена — передаем False (не редактируем), иначе True (редактируем)
        self._panel.set_editable(not is_readonly)
        
        # Обновляем статус и кнопки
        if is_readonly:
            self._status.show_text(f'Только чтение: {rel_path}')
        else:
            self._status.show_editing(rel_path)
            
        self._update_buttons()

    def apply_form_data(self, title: str, category: str):
        """Обновить метаданные файла из формы (без сохранения на диск)."""
        meta = self._panel.get_yaml_meta()
        if not meta:
            return
            
        changed = False
        if meta.get('title') != title:
            meta['title'] = title
            changed = True
        if (meta.get('category') or meta.get('type')) != category:
            meta['category'] = category
            changed = True
            
        if changed:
            # Помечаем, что есть изменения (для кнопки Сохранить)
            self._panel.text.insert(tk.END, " ")
            self._panel.text.delete("end-2c", "end-1c")
            self._panel._notify_modified()
            self._status.show_text('Форма применена (не сохранено)')

    def save(self):
        """Сохранить текущее содержимое на диск."""
        ok, error = self._panel.save_to_disk()

        if ok:
            self._status.show_text('Сохранено')
            # Если открыта таблица Vault — обновить её
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except Exception:
                    pass
        else:
            self._status.show_error(error or 'Не удалось сохранить')

        self._update_buttons()

    def undo(self):
        self._panel.undo()
        self._update_buttons()

    def exit(self):
        if not self._panel.get_full_path():
            self._return_to_files()
            return

        if not self._panel.is_modified():
            self.close_without_save()
            return

        rel_path = self._panel.get_rel_path() or 'файл'
        answer = messagebox.askyesnocancel(
            'Закрыть файл',
            f'Файл {rel_path} изменён.\n\n'
            'Сохранить перед закрытием?\n\n'
            '    Да      — сохранить\n'
            '    Нет     — выйти без сохранения\n'
            '    Отмена  — вернуться в редактор',
            parent=self._gui.root,
        )

        if answer is None:
            return

        if answer:
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(error or 'Не удалось сохранить')
                self._update_buttons()
                return
            self._status.show_text('Сохранено')
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except Exception:
                    pass
            self.close_without_save()
            return

        self.close_without_save()

    def try_close_for_mode_switch(self):
        """Закрыть файл перед сменой режима (Проект/Vault)."""
        if not self._panel.get_full_path():
            return True
            
        if not self._panel.is_modified():
            self._panel.close_file()
            self._status.show_text('Готов')
            self._update_buttons()
            return True
            
        rel_path = self._panel.get_rel_path() or 'файл'
        answer = messagebox.askyesnocancel(
            'Сменить режим',
            f'Файл {rel_path} изменён.\n\n'
            'Сохранить перед сменой режима?\n\n'
            '    Да      — сохранить\n'
            '    Нет     — не сохранять\n'
            '    Отмена  — остаться в текущем режиме',
            parent=self._gui.root,
        )
        
        if answer is None:
            return False
            
        if answer:
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(error or 'Не удалось сохранить')
                self._update_buttons()
                return False
            self._status.show_text('Сохранено')
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except Exception:
                    pass
            
        self._panel.close_file()
        self._update_buttons()
        return True

    def close_without_save(self):
        self._panel.close_file()
        self._status.show_text('Готов')
        self._update_buttons()
        self._return_to_files()

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    def _return_to_files(self):
        try:
            self._gui.notebook.select(self._gui.tab_files)
        except Exception:
            pass

    def _on_modified_change(self, changed):
        self._update_buttons()

    def _update_buttons(self):
        modified = self._panel.is_modified()
        can_undo = self._panel.can_undo()
        has_file = bool(self._panel.get_full_path())

        self._toolbar.set_save_enabled(modified)
        self._toolbar.set_undo_enabled(can_undo)
        self._toolbar.set_close_enabled(has_file)