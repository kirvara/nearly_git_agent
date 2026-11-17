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
        from ui.editor.formatting.markdown import apply_format
        apply_format(self, fmt_type)

    def apply_size(self, pt):
        """Применить размер шрифта к выделенному тексту (.txt/.im)."""
        from ui.editor.formatting.helpers import apply_size
        apply_size(self, pt)

    def save(self):
        """Сохранить текущее содержимое на диск."""
        block = self._syntax_block_message()
        if block:
            self._status.show_error('Сохранение отменено: ошибки')
            messagebox.showerror('Анализатор кода', block, parent=self._gui.root)
            self._update_buttons()
            return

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

        total_lines = int(self._panel.text.index('end-1c').split('.')[0])
        line_num = min(line_num, total_lines)

        target_index = f'{line_num}.0'
        self._panel.text.mark_set(tk.INSERT, target_index)
        self._panel.text.see(target_index)
        self._panel.text.focus_set()
        self._update_position()
        self._status.show_text(f'Переход на строку {line_num}')

    def check_syntax(self):
        """Проверить текущий файл (кнопка «Проверить синтаксис»)."""
        full_path = self._panel.get_full_path()
        if not full_path:
            return

        from core.settings import get_linter_mode
        mode = get_linter_mode()

        self._status.show_text('Проверка...')
        self._gui.root.update_idletasks()

        if mode == 'simple':
            # Простой режим: syntax_check (быстро), но единое сообщение
            try:
                issues = self._syntax_errors()
            except (OSError, ValueError, SyntaxError) as e:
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
                    'Анализатор кода',
                    'Ошибок не найдено.',
                    parent=self._gui.root,
                )
            else:
                self._status.show_error(f'Ошибок: {len(issues)}')
                msg = f'Style: 0  Warning: 0  Error: {len(issues)}\n\n'
                msg += '\n'.join(issues[:10])
                if len(issues) > 10:
                    msg += f'\n...и ещё {len(issues) - 10}'
                messagebox.showerror('Анализатор кода', msg, parent=self._gui.root)

        else:
            # Строгий / Плавный: линтер
            if not full_path.endswith('.py'):
                self._status.show_text('Линтер проверяет только .py')
                messagebox.showinfo(
                    'Анализатор кода',
                    'Линтер проверяет только .py файлы.',
                    parent=self._gui.root,
                )
                self._update_buttons()
                return

            try:
                from core.linter_barrier import check_text
                text = self._panel._extract_body()
                _, errors, summary = check_text(text, full_path, mode)
            except (OSError, ValueError, SyntaxError) as e:
                self._status.show_error(f'Ошибка проверки: {e}')
                messagebox.showerror(
                    'Ошибка',
                    f'Не удалось выполнить проверку:\n{e}',
                    parent=self._gui.root,
                )
                self._update_buttons()
                return

            if not errors:
                self._status.show_text('Ошибок не найдено')
                messagebox.showinfo(
                    'Анализатор кода',
                    'Ошибок не найдено.',
                    parent=self._gui.root,
                )
            else:
                self._status.show_error(f'Ошибок: {len(errors)}')
                msg = self._format_linter_message(errors, summary)
                messagebox.showerror('Анализатор кода', msg, parent=self._gui.root)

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
                messagebox.showerror('Анализатор кода', block, parent=self._gui.root)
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
                messagebox.showerror('Анализатор кода', block, parent=self._gui.root)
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

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    def _format_linter_message(self, errors, summary) -> str:
        """Сформировать текст сообщения для messagebox."""
        lines = [
            f"Style: {summary.get('style', 0)}  " +
            f"Warning: {summary.get('warning', 0)}  " +
            f"Error: {summary.get('error', 0)}",
            ''
        ]
        for e in errors:
            lines.append(f"[{e['severity']}] {e['code']} {e['message']} (стр. {e['line']})")
        return '\n'.join(lines)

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
        """Барьер: проверяет код (syntax_check для simple, линтер для strict/soft)."""
        from core.settings import get_linter_mode

        full_path = self._panel.get_full_path()
        if not full_path:
            return None

        mode = get_linter_mode()
        if mode == 'simple':
            from core.syntax_check import ensure_clean
            text = self._panel._extract_body()
            rel_path = self._panel.get_rel_path() or 'файл'
            return ensure_clean(text, full_path, rel_path)
        else:
            if not full_path.endswith('.py'):
                return None
            from core.linter_barrier import check_text
            text = self._panel._extract_body()
            _, errors, summary = check_text(text, full_path, mode)
            if not errors:
                return None
            return self._format_linter_message(errors, summary)
      
    def _return_to_files(self):
        try:
            self._gui.notebook.select(self._gui.tab_files)
        except tk.TclError as e:
            print(f"Не удалось вернуться к файлам: {e}")

    def _on_modified_change(self, changed):
        self._update_buttons()

    def _update_position(self, event=None):
        """Обновить в тулбаре позицию курсора (Стр. N стлб. M)."""
        try:
            idx = self._panel.text.index(tk.INSERT)
            line, col = idx.split('.')
            self._toolbar.set_position(int(line), int(col) + 1)
        except (ValueError, tk.TclError) as e:
            print(f"Не удалось обновить позицию: {e}")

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
        from ui.editor.formatting.visual import apply_visual_format
        apply_visual_format(self, fmt_type)

    # --- ДОБАВЛЕНО ДЛЯ РАЗБИЕНИЯ ПО 80 СИМВОЛОВ ---
    def has_selection(self) -> bool:
        """Есть ли выделенный текст в редакторе."""
        try:
            return bool(self._panel.text.tag_ranges(tk.SEL))
        except tk.TclError as e:
            print(f"Не удалось проверить выделение: {e}")
            return False

    def _on_selection_changed(self, event=None):
        """Сообщить главному меню, изменилось ли выделение."""
        if hasattr(self._gui, 'update_menu_state'):
            self._gui.update_menu_state()

    def export_to_word(self):
        """Экспортировать текущий открытый файл в Word (.docx)."""
        from ui.editor.export.word import run_export_to_word
        run_export_to_word(self)

    def export_to_pdf(self):
        """Экспортировать текущий открытый файл в PDF (.pdf)."""
        from ui.editor.export.pdf import run_export_to_pdf
        run_export_to_pdf(self)

    def apply_code_block(self):
        """Обернуть выделенный текст в блок кода (```) или вставить пустой."""
        from ui.editor.formatting.helpers import apply_code_block
        apply_code_block(self)

    def format_80_chars(self):
        """Разбить выделенные строки по 80 символов (по ближайшему пробелу)."""
        from ui.editor.formatting.helpers import format_80_chars
        format_80_chars(self)