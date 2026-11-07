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

        self._panel.set_on_modified_change(self._on_modified_change)

        # Отслеживание позиции курсора (Стр. N стлб. M)
        self._panel.text.bind('<KeyRelease>', self._update_position)
        self._panel.text.bind('<ButtonRelease-1>', self._update_position)
        # ЛКМ по тексту: снять подсветку поиска (поле «Поиск» не чистим).
        # add='+' — не перебиваем другие привязки <Button-1>.
        self._panel.text.bind('<Button-1>', self._on_text_click, add='+')

        # Отслеживание выделения для активации пункта меню
        self._panel.text.bind('<<Selection>>', self._on_selection_changed, add='+')
        self._panel.text.bind('<ButtonRelease-1>', self._on_selection_changed, add='+')
        self._panel.text.bind('<KeyRelease>', self._on_selection_changed, add='+')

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

        self._update_position()
        self._update_buttons()
        self._update_format_buttons()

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

    # --- Форматирование ---
    def apply_format(self, fmt_type):
        """Применить форматирование к выделенному тексту."""
        text_widget = self._panel.text

        # Определяем .md это или .txt/.im
        full_path = self._panel.get_full_path() or ''
        is_markdown = full_path.lower().endswith('.md')

        # Если файл НЕ .md — уходим в ветку визуальных тегов
        if not is_markdown:
            self._apply_visual_format(fmt_type)
            return

        # Если нет выделения — сообщаем и выходим.
        try:
            sel_start = text_widget.index(tk.SEL_FIRST)
            sel_end = text_widget.index(tk.SEL_LAST)
            selected_text = text_widget.get(sel_start, sel_end)
        except tk.TclError:
            self._status.show_text('Выделите текст для форматирования')
            return

        # Если выделение пустое (например, кликнули в пустое место) — не применяем
        if not selected_text.strip():
            self._status.show_text('Выделите текст для форматирования')
            return

        # Формируем замену
        if fmt_type == 'bold':
            new_text = f'**{selected_text}**'
        elif fmt_type == 'italic':
            new_text = f'*{selected_text}*'
        elif fmt_type == 'bold_italic':
            new_text = f'***{selected_text}***'
        elif fmt_type.startswith('H'):
            level = fmt_type[1]
            new_text = f'{"#" * int(level)} {selected_text}'
        else:
            return

        # Пытаемся заменить (если поле read-only — выбросит TclError)
        try:
            text_widget.delete(sel_start, sel_end)
            text_widget.insert(sel_start, new_text)
            text_widget.focus_set()
            
            # Получаем позиции для нового форматирования
            end_idx = f'{sel_start}+{len(new_text)}c'
            text_widget.mark_set(tk.INSERT, end_idx)
            
            self._panel._notify_modified()
            self._status.show_text('Форматирование применено')
            
            # --- ФИКС: Перерисовка Markdown-тегов вручную ---
            try:
                from ui.editor.markdown_parser import TAG_H1, TAG_H2, TAG_H3, TAG_BOLD, TAG_ITALIC
            except ImportError:
                return # Если парсер не найден, выходим (теги останутся как есть)

            # 1. Удаляем старые теги форматирования со всего текста
            text_widget.tag_remove(TAG_H1, '1.0', tk.END)
            text_widget.tag_remove(TAG_H2, '1.0', tk.END)
            text_widget.tag_remove(TAG_H3, '1.0', tk.END)
            text_widget.tag_remove(TAG_BOLD, '1.0', tk.END)
            text_widget.tag_remove(TAG_ITALIC, '1.0', tk.END)
            
            # 2. Накладываем нужный тег ровно на измененный кусок
            if fmt_type == 'bold':
                text_widget.tag_add(TAG_BOLD, sel_start, end_idx)
            elif fmt_type == 'italic':
                text_widget.tag_add(TAG_ITALIC, sel_start, end_idx)
            elif fmt_type == 'bold_italic':
                text_widget.tag_add(TAG_BOLD, sel_start, end_idx)
                text_widget.tag_add(TAG_ITALIC, sel_start, end_idx)
            elif fmt_type.startswith('H'):
                level = fmt_type[1]
                if level == '1': text_widget.tag_add(TAG_H1, sel_start, end_idx)
                elif level == '2': text_widget.tag_add(TAG_H2, sel_start, end_idx)
                elif level == '3': text_widget.tag_add(TAG_H3, sel_start, end_idx)
                # H4 можно добавить по аналогии, если он есть в markdown_parser.py

        except tk.TclError:
            self._status.show_text('Редактор в режиме "Только чтение"')

    def apply_size(self, pt):
        """Применить размер шрифта к выделенному тексту (.txt/.im)."""
        full_path = self._panel.get_full_path() or ''
        is_markdown = full_path.lower().endswith('.md')

        # Для .md размеры пока не поддерживаем — тихо игнорируем
        if is_markdown:
            self._status.show_text('Размер доступен только для .txt/.im')
            return

        text_widget = self._panel.text
        try:
            sel_start = text_widget.index(tk.SEL_FIRST)
            sel_end = text_widget.index(tk.SEL_LAST)
        except tk.TclError:
            self._status.show_text('Выделите текст для изменения размера')
            return

        if not text_widget.get(sel_start, sel_end).strip():
            self._status.show_text('Выделите текст для изменения размера')
            return

        try:
            self._panel.apply_size(sel_start, sel_end, pt)
            text_widget.focus_set()
            self._status.show_text(f'Размер {pt} pt применён')
        except tk.TclError:
            self._status.show_text('Редактор в режиме "Только чтение"')

    def save(self):
        """Сохранить текущее содержимое на диск."""
        block = self._syntax_block_message()
        if block:
            self._status.show_error('Сохранение отменено: ошибки синтаксиса')
            messagebox.showerror('Ошибка синтаксиса', block, parent=self._gui.root)
            self._update_buttons()
            return

        ok, error = self._panel.save_to_disk()

        if ok:
            self._status.show_text('Сохранено')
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

        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(query, insert_pos, stopindex=tk.END, nocase=True)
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

        insert_pos = self._panel.text.index(tk.INSERT)
        pos = self._panel.text.search(query, insert_pos, stopindex='1.0', backwards=True, nocase=True)
        if not pos:
            pos = last_pos

        end = f'{pos}+{len(query)}c'
        self._panel.text.tag_add('find_current', pos, end)
        self._panel.text.mark_set(tk.INSERT, pos)
        self._panel.text.see(pos)
        self._status.show_text(f'Найдено: {count} вхождений "{query}"')

    def _on_text_click(self, event=None):
        """ЛКМ по тексту: снять подсветку найденного, поле «Поиск» не трогать."""
        try:
            text = self._panel.text
            text.tag_remove('find_all', '1.0', tk.END)
            text.tag_remove('find_current', '1.0', tk.END)
        except tk.TclError:
            pass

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

        total_lines = int(self._panel.text.index('end-1c').split('.')[0])
        if line_num > total_lines:
            line_num = total_lines

        target_index = f'{line_num}.0'
        self._panel.text.mark_set(tk.INSERT, target_index)
        self._panel.text.see(target_index)
        self._panel.text.focus_set()
        self._update_position()
        self._status.show_text(f'Переход на строку {line_num}')

    def check_syntax(self):
        """Проверить синтаксис текущего файла (кнопка «Проверить»)."""
        full_path = self._panel.get_full_path()
        if not full_path:
            return

        self._status.show_text('Проверка синтаксиса...')
        self._gui.root.update_idletasks()

        try:
            issues = self._syntax_errors()
        except Exception as e:
            self._status.show_error(f'Ошибка проверки: {e}')
            messagebox.showerror(
                'Ошибка',
                f'Не удалось выполнить проверку:\n{e}',
                parent=self._gui.root,
            )
            self._update_buttons()
            return

        if not issues:
            self._status.show_text('Синтаксис в порядке')
            messagebox.showinfo(
                'Проверка синтаксиса',
                'Синтаксических ошибок не найдено.',
                parent=self._gui.root,
            )
        else:
            self._status.show_error(f'Ошибок: {len(issues)}')
            msg = '\n'.join(issues[:10])
            if len(issues) > 10:
                msg += f'\n...и ещё {len(issues) - 10}'
            messagebox.showerror('Ошибки синтаксиса', msg, parent=self._gui.root)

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
                self._status.show_error('Сохранение отменено: ошибки синтаксиса')
                messagebox.showerror('Ошибка синтаксиса', block, parent=self._gui.root)
                self._update_buttons()
                return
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
            block = self._syntax_block_message()
            if block:
                self._status.show_error('Сохранение отменено: ошибки синтаксиса')
                messagebox.showerror('Ошибка синтаксиса', block, parent=self._gui.root)
                self._update_buttons()
                return False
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

    def _syntax_errors(self) -> list[str]:
        """Собрать список ошибок синтаксиса для текущего файла."""
        from core.syntax_check import collect_editor_errors

        full_path = self._panel.get_full_path()
        if not full_path:
            return []

        text = self._panel._extract_body()
        rel_path = self._panel.get_rel_path() or 'файл'
        return collect_editor_errors(text, full_path, rel_path)

    def _syntax_block_message(self) -> str | None:
        """Единый барьер для сохранения/коммита/архивации."""
        from core.syntax_check import ensure_clean

        full_path = self._panel.get_full_path()
        if not full_path:
            return None

        text = self._panel._extract_body()
        rel_path = self._panel.get_rel_path() or 'файл'
        return ensure_clean(text, full_path, rel_path)

    def _return_to_files(self):
        try:
            self._gui.notebook.select(self._gui.tab_files)
        except Exception:
            pass

    def _on_modified_change(self, changed):
        self._update_buttons()

    def _update_position(self, event=None):
        """Обновить в тулбаре позицию курсора (Стр. N стлб. M)."""
        try:
            idx = self._panel.text.index(tk.INSERT)
            line, col = idx.split('.')
            self._toolbar.set_position(int(line), int(col) + 1)
        except Exception:
            pass

    def _update_buttons(self):
        modified = self._panel.is_modified()
        can_undo = self._panel.can_undo()
        has_file = bool(self._panel.get_full_path())

        self._toolbar.set_save_enabled(modified)
        self._toolbar.set_undo_enabled(can_undo)
        self._toolbar.set_close_enabled(has_file)
        self._toolbar.set_check_syntax_enabled(has_file)

        self._update_format_buttons()

    def _update_format_buttons(self):
        """Обновить состояние кнопок форматирования в зависимости от режима."""
        is_readonly = self._gui.settings_data.get('editor_read_only', False)
        has_file = bool(self._panel.get_full_path())
        
        self._toolbar.set_format_enabled(has_file and not is_readonly)

    def _apply_visual_format(self, fmt_type):
        """Наложить визуальный Tkinter-тег на выделенный текст (.txt/.im)."""
        text_widget = self._panel.text

        try:
            sel_start = text_widget.index(tk.SEL_FIRST)
            sel_end = text_widget.index(tk.SEL_LAST)
        except tk.TclError:
            self._status.show_text('Выделите текст для форматирования')
            return

        if not text_widget.get(sel_start, sel_end).strip():
            self._status.show_text('Выделите текст для форматирования')
            return

        tag_map = {
            'bold': ['fmt_bold'],
            'italic': ['fmt_italic'],
            'bold_italic': ['fmt_bold', 'fmt_italic'],
            'H1': ['fmt_h1'],
            'H2': ['fmt_h2'],
            'H3': ['fmt_h3'],
            'H4': ['fmt_h4'],
        }
        tags = tag_map.get(fmt_type)
        if not tags:
            return

        try:
            for tag in tags:
                text_widget.tag_add(tag, sel_start, sel_end)
            text_widget.focus_set()
            self._panel._notify_modified()
            self._status.show_text('Форматирование применено')
            self._panel.mark_visual_changed() # <--- ДОБАВЛЕНО: Активирует кнопку "Сохранить"
        except tk.TclError:
            self._status.show_text('Редактор в режиме "Только чтение"')

    # --- ДОБАВЛЕНО ДЛЯ РАЗБИЕНИЯ ПО 80 СИМВОЛОВ ---
    def has_selection(self) -> bool:
        """Есть ли выделенный текст в редакторе."""
        try:
            return bool(self._panel.text.tag_ranges(tk.SEL))
        except tk.TclError:
            return False

    def _on_selection_changed(self, event=None):
        """Сообщить главному меню, изменилось ли выделение."""
        if hasattr(self._gui, 'update_menu_state'):
            self._gui.update_menu_state()

    def export_to_word(self):
        """Экспортировать текущий открытый файл в Word (.docx)."""
        from tkinter import filedialog, messagebox
        from core.word_exporter import export_to_docx
        import os

        full_path = self._panel.get_full_path()
        if not full_path:
            self._status.show_text('Нет открытого файла для экспорта')
            return

        # Берем текст без заголовка (который добавляет preview.py)
        text = self._panel._extract_body()
        if not text.strip():
            messagebox.showwarning('Экспорт', 'Файл пуст', parent=self._gui.root)
            return

        # Предлагаем имя файла по умолчанию (рядом с исходным)
        base_name = os.path.splitext(os.path.basename(full_path))[0] + '.docx'
        initial_dir = os.path.dirname(full_path)

        save_path = filedialog.asksaveasfilename(
            parent=self._gui.root,
            title='Экспорт в Word',
            initialdir=initial_dir,
            initialfile=base_name,
            defaultextension='.docx',
            filetypes=[('Документ Word', '*.docx'), ('Все файлы', '*.*')]
        )

        if not save_path:
            return  # Отмена

        self._status.show_text('Генерация Word документа...')
        self._gui.root.update_idletasks()

        title = os.path.basename(full_path)
        success = export_to_docx(text, save_path, title=title)

        if success:
            self._status.show_text('Экспорт в Word завершен')
            messagebox.showinfo('Готово', f'Файл успешно сохранён:\n{save_path}', parent=self._gui.root)
        else:
            self._status.show_error('Ошибка экспорта')
            messagebox.showerror('Ошибка', 'Не удалось создать документ Word.', parent=self._gui.root)

    def export_to_pdf(self):
        """Экспортировать текущий открытый файл в PDF (.pdf)."""
        from tkinter import filedialog, messagebox
        from core.word_exporter import export_to_docx
        from core.pdf_exporter import export_docx_to_pdf
        import os
        import tempfile

        full_path = self._panel.get_full_path()
        if not full_path:
            self._status.show_text('Нет открытого файла для экспорта')
            return

        text = self._panel._extract_body()
        if not text.strip():
            messagebox.showwarning('Экспорт', 'Файл пуст', parent=self._gui.root)
            return

        # Предлагаем имя файла по умолчанию
        base_name = os.path.splitext(os.path.basename(full_path))[0] + '.pdf'
        initial_dir = os.path.dirname(full_path)

        save_path = filedialog.asksaveasfilename(
            parent=self._gui.root,
            title='Экспорт в PDF',
            initialdir=initial_dir,
            initialfile=base_name,
            defaultextension='.pdf',
            filetypes=[('PDF документ', '*.pdf'), ('Все файлы', '*.*')]
        )

        if not save_path:
            return  # Отмена

        self._status.show_text('Генерация PDF...')
        self._gui.root.update_idletasks()

        # 1. Создаем временный DOCX
        fd, tmp_docx = tempfile.mkstemp(suffix=".docx")
        os.close(fd)

        try:
            title = os.path.basename(full_path)
            # 2. Сохраняем текст во временный DOCX
            success = export_to_docx(text, tmp_docx, title=title)
            if not success:
                raise Exception("Не удалось создать временный Word-файл.")

            # 3. Конвертируем DOCX в PDF
            ok, msg = export_docx_to_pdf(tmp_docx, save_path)

            if ok:
                self._status.show_text('Экспорт в PDF завершен')
                messagebox.showinfo('Готово', f'Файл успешно сохранён:\n{save_path}', parent=self._gui.root)
            else:
                self._status.show_error('Ошибка экспорта')
                messagebox.showerror('Ошибка PDF', msg, parent=self._gui.root)

        except Exception as e:
            self._status.show_error('Ошибка экспорта')
            messagebox.showerror('Ошибка', f'Не удалось создать PDF:\n{e}', parent=self._gui.root)
            
        finally:
            # 4. Удаляем временный файл в любом случае
            if os.path.exists(tmp_docx):
                try:
                    os.remove(tmp_docx)
                except Exception:
                    pass

    def apply_code_block(self):
        """Обернуть выделенный текст в блок кода (```) или вставить пустой."""
        text_widget = self._panel.text
        full_path = self._panel.get_full_path() or ''
        is_markdown = full_path.lower().endswith('.md')

        if not is_markdown:
            self._status.show_text('Вставка кода доступна только в .md файлах')
            return

        try:
            sel_start = text_widget.index(tk.SEL_FIRST)
            sel_end = text_widget.index(tk.SEL_LAST)
            selected_text = text_widget.get(sel_start, sel_end)
        except tk.TclError:
            # Нет выделения — вставляем пустой блок
            text_widget.insert(tk.INSERT, "```\n\n```\n")
            text_widget.mark_set(tk.INSERT, "insert-5c") 
            text_widget.focus_set()
            self._panel._notify_modified()
            self._status.show_text('Вставлен блок кода')
            return

        if not selected_text.strip():
            self._status.show_text('Выделите текст для оборачивания в код')
            return

        # Если текст выделен — оборачиваем
        new_text = f"```\n{selected_text}\n```"
        try:
            text_widget.delete(sel_start, sel_end)
            text_widget.insert(sel_start, new_text)
            text_widget.focus_set()
            
            # Принудительно удаляем теги кода со всего текста, 
            # чтобы парсер не красил лишнее
            from ui.editor.markdown_parser import TAG_CODE
            text_widget.tag_remove(TAG_CODE, '1.0', tk.END)
            
            # Теперь накладываем тег кода ровно на наш блок
            text_widget.tag_add(TAG_CODE, sel_start, f'{sel_start}+{len(new_text)}c')
            
            text_widget.mark_set(tk.INSERT, f'{sel_start}+{len(new_text)}c')
            self._panel._notify_modified()
            self._status.show_text('Текст обёрнут в блок кода')
                
        except tk.TclError:
            self._status.show_text('Редактор в режиме "Только чтение"')

    def format_80_chars(self):
        """Разбить выделенные строки по 80 символов (по ближайшему пробелу)."""
        text_widget = self._panel.text
        try:
            sel_start = text_widget.index(tk.SEL_FIRST)
            sel_end = text_widget.index(tk.SEL_LAST)
        except tk.TclError:
            self._status.show_text('Выделите текст для форматирования')
            return

        selected_text = text_widget.get(sel_start, sel_end)
        if not selected_text.strip():
            self._status.show_text('Выделите текст для форматирования')
            return

        def wrap_line(line: str, limit: int = 80) -> str:
            if len(line) <= limit:
                return line
            split_pos = line.rfind(' ', 0, limit + 1)
            if split_pos == -1:
                split_pos = limit
            return line[:split_pos] + '\n' + wrap_line(line[split_pos+1:], limit)

        lines = selected_text.split('\n')
        new_lines = [wrap_line(l, 80) for l in lines]
        new_text = '\n'.join(new_lines)

        text_widget.delete(sel_start, sel_end)
        text_widget.insert(sel_start, new_text)
        
        # ВАЖНО: НЕ оставляем выделение после форматирования, чтобы не ломать клики
        # text_widget.tag_add(tk.SEL, sel_start, f"{sel_start}+{len(new_text)}c") 
        
        self._panel._notify_modified()
        self._status.show_text('Выделенный блок разбит по 80 символов')
        
        # Возвращаем фокус на текстовое поле, чтобы мышь снова работала
        text_widget.focus_set()
        
        self._on_selection_changed()