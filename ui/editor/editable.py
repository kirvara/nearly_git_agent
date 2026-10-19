# -*- coding: utf-8 -*-
"""Сборщик режима редактирования для вкладки «Редактор»."""

import tkinter as tk
from tkinter import messagebox
import re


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
        self._toolbar.btn_check_syntax.config(command=self.check_syntax)
        
        # Привязка кнопок поиска и перехода (они уже настроены в тулбаре через лямбды, 
        # но для надежности можно переопределить здесь, если нужно)
        # self._toolbar.btn_search_next.config(command=self.search_next)
        # self._toolbar.btn_search_prev.config(command=self.search_prev)
        # self._toolbar.btn_go_to_line.config(command=self.go_to_line)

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

    def toggle_search(self, show=True):
        """Показать/скрыть панель поиска."""
        if show:
            self._toolbar.show_search()
        else:
            self._toolbar.hide_search()

    def search_next(self):
        """Найти следующее вхождение."""
        query = self._toolbar.get_search_query()
        if not query:
            return

        # Удаляем старую подсветку
        self._panel.text.tag_remove('find_all', '1.0', tk.END)
        self._panel.text.tag_remove('find_current', '1.0', tk.END)

        # Ищем все вхождения
        start = '1.0'
        count = 0
        first_pos = None
        
        while True:
            pos = self._panel.text.search(query, start, stopindex=tk.END, nocase=True)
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
            return

        # Находим следующее вхождение после курсора
        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(query, insert_pos, stopindex=tk.END, nocase=True)
        if not pos:
            pos = first_pos  # Если дошли до конца, начинаем сначала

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

        # Удаляем старую подсветку
        self._panel.text.tag_remove('find_all', '1.0', tk.END)
        self._panel.text.tag_remove('find_current', '1.0', tk.END)

        # Ищем все вхождения
        start = '1.0'
        count = 0
        last_pos = None
        
        while True:
            pos = self._panel.text.search(query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f'{pos}+{len(query)}c'
            self._panel.text.tag_add('find_all', pos, end)
            last_pos = pos
            count += 1
            start = end

        if count == 0:
            self._status.show_text(f'Не найдено: "{query}"')
            return

        # Находим предыдущее вхождение до курсора
        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(query, insert_pos, stopindex='1.0', backwards=True, nocase=True)
        if not pos:
            pos = last_pos  # Если дошли до начала, начинаем с конца

        end = f'{pos}+{len(query)}c'
        self._panel.text.tag_add('find_current', pos, end)
        self._panel.text.mark_set(tk.INSERT, pos)
        self._panel.text.see(pos)
        self._status.show_text(f'Найдено: {count} вхождений "{query}"')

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

        # Получаем общее количество строк в тексте
        total_lines = int(self._panel.text.index('end-1c').split('.')[0])
        if line_num > total_lines:
            line_num = total_lines

        target_index = f'{line_num}.0'
        self._panel.text.mark_set(tk.INSERT, target_index)
        self._panel.text.see(target_index)
        self._panel.text.focus_set()
        self._status.show_text(f'Переход на строку {line_num}')

    def check_syntax(self):
        """Проверить синтаксис текущего файла (поддерживает .py и блоки ```python в .md)."""
        from core.syntax_check import check_text
        
        full_path = self._panel.get_full_path()
        if not full_path:
            return

        self._status.show_text('Проверка синтаксиса...')
        self._gui.root.update_idletasks()
        
        try:
            # Получаем текст из редактора (без служебной шапки)
            text = self._panel._extract_body()
            filename = self._panel.get_rel_path() or 'файл'
            
            # Если это Markdown, ищем блоки с python-кодом
            if full_path.endswith('.md'):
                # Ищем всё между ```python и ```
                blocks = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
                if not blocks:
                    self._status.show_text('Синтаксис в порядке')
                    messagebox.showinfo('Проверка синтаксиса', 'Python-блоков в файле не найдено.', parent=self._gui.root)
                    return
                # Проверяем все найденные блоки
                issues = []
                for i, block in enumerate(blocks):
                    err = check_text(block, f'{filename} (блок {i+1})')
                    if err:
                        issues.append(err)
            else:
                # Обычный .py файл
                err = check_text(text, filename)
                issues = [err] if err else []

            # Выводим результат
            if not issues:
                self._status.show_text('Синтаксис в порядке')
                messagebox.showinfo('Проверка синтаксиса', 'Синтаксических ошибок не найдено.', parent=self._gui.root)
            else:
                self._status.show_error(f'Ошибок: {len(issues)}')
                msg = '\n'.join(issues[:10])
                if len(issues) > 10:
                    msg += f'\n...и ещё {len(issues) - 10}'
                messagebox.showerror('Ошибки синтаксиса', msg, parent=self._gui.root)
                
        except Exception as e:
            self._status.show_error(f'Ошибка проверки: {e}')
            messagebox.showerror('Ошибка', f'Не удалось выполнить проверку:\n{e}', parent=self._gui.root)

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
        self._toolbar.set_check_syntax_enabled(has_file)