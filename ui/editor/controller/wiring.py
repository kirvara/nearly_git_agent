"""Привязка тулбара и слежение за состоянием редактора."""

import tkinter as tk


class WiringMixin:
    """Подключение контроллера к тулбару, панели и статусу."""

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
        self._panel.text.bind(
            '<ButtonRelease-1>', self._update_position)
        # ЛКМ по тексту: снять подсветку поиска («Поиск» не чистим).
        # add='+' — не перебиваем другие привязки <Button-1>.
        self._panel.text.bind(
            '<Button-1>', self._on_text_click, add='+')

        # Отслеживание выделения для активации пункта меню
        self._panel.text.bind(
            '<<Selection>>', self._on_selection_changed, add='+')
        self._panel.text.bind(
            '<ButtonRelease-1>', self._on_selection_changed, add='+')
        self._panel.text.bind(
            '<KeyRelease>', self._on_selection_changed, add='+')

        self._update_buttons()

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
        """Обновить состояние кнопок форматирования (режим и файл)."""
        is_readonly = self._gui.settings_data.get(
            'editor_read_only', False)
        has_file = bool(self._panel.get_full_path())

        self._toolbar.set_format_enabled(has_file and not is_readonly)

    def _on_selection_changed(self, event=None):
        """Сообщить главному меню, изменилось ли выделение."""
        if hasattr(self._gui, 'update_menu_state'):
            self._gui.update_menu_state()

    def has_selection(self) -> bool:
        """Есть ли выделенный текст в редакторе."""
        try:
            return bool(self._panel.text.tag_ranges(tk.SEL))
        except tk.TclError as e:
            print(f"Не удалось проверить выделение: {e}")
            return False

    def _return_to_files(self):
        try:
            self._gui.notebook.select(self._gui.tab_files)
        except tk.TclError as e:
            print(f"Не удалось вернуться к файлам: {e}")
