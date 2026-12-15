"""Жизненный цикл файла: открытие, сохранение, закрытие."""

import tkinter as tk
from tkinter import messagebox


class FileOpsMixin:
    """Открытие файла, сохранение и выход с барьером синтаксиса."""

    def enter(self, full_path, rel_path):
        self._panel.show_file(full_path, rel_path)

        # Читаем настройку из GUI (по умолчанию False — можно
        # редактировать)
        is_readonly = self._gui.settings_data.get(
            'editor_read_only', False)

        # Включена — False (не редактируем), иначе True (редактируем)
        self._panel.set_editable(not is_readonly)

        if is_readonly:
            self._status.show_text(f'Только чтение: {rel_path}')
        else:
            self._status.show_editing(rel_path)

        self._update_position()
        self._update_buttons()
        self._update_format_buttons()

    def apply_form_data(self, title: str, category: str):
        """Обновить метаданные файла из формы (без сохранения)."""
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

    def _ensure_trailing_newline(self):
        """Дописать перевод строки в конец текста, если его нет."""
        text = self._panel.text.get('1.0', 'end-1c')
        if text and not text.endswith('\n'):
            self._panel.text.insert('end', '\n')

    def save(self):
        """Сохранить текущее содержимое на диск."""
        block = self._syntax_block_message()
        if block:
            self._status.show_error('Сохранение отменено: ошибки')
            messagebox.showerror(
                'Анализатор кода', block, parent=self._gui.root)
            self._update_buttons()
            return

        self._ensure_trailing_newline()
        ok, error = self._panel.save_to_disk()

        if ok:
            self._status.show_text('Сохранено')
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except tk.TclError as e:
                    print(f"Не удалось обновить таблицу: {e}")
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
            block = self._syntax_block_message()
            if block:
                self._status.show_error('Сохранение отменено: ошибки')
                messagebox.showerror(
                    'Анализатор кода', block, parent=self._gui.root)
                self._update_buttons()
                return
            self._ensure_trailing_newline()
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(
                    error or 'Не удалось сохранить')
                self._update_buttons()
                return
            self._status.show_text('Сохранено')
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except tk.TclError as e:
                    print(f"Не удалось обновить таблицу: {e}")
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
            block = self._syntax_block_message()
            if block:
                self._status.show_error('Сохранение отменено: ошибки')
                messagebox.showerror(
                    'Анализатор кода', block, parent=self._gui.root)
                self._update_buttons()
                return False
            self._ensure_trailing_newline()
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(
                    error or 'Не удалось сохранить')
                self._update_buttons()
                return False
            self._status.show_text('Сохранено')
            if hasattr(self._gui, 'vault_table'):
                try:
                    self._gui.vault_table.refresh()
                except tk.TclError as e:
                    print(f"Не удалось обновить таблицу: {e}")

        self._panel.close_file()
        self._update_buttons()
        return True

    def close_without_save(self):
        self._panel.close_file()
        self._status.show_text('Готов')
        self._update_buttons()
        self._return_to_files()
