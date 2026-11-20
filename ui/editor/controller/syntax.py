"""Проверка синтаксиса: кнопка и барьер сохранения."""

from tkinter import messagebox


class SyntaxMixin:
    """Кнопка «Проверить синтаксис» и барьер перед сохранением."""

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
            # Простой режим: syntax_check (быстро), единое сообщение
            try:
                issues = self._syntax_errors()
            except (OSError, ValueError, SyntaxError) as e:
                self._show_check_error(e)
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
                messagebox.showerror(
                    'Анализатор кода', msg, parent=self._gui.root)
        else:
            self._check_with_linter(full_path)

        self._update_buttons()

    def _check_with_linter(self, full_path):
        """Строгий/Плавный режим: линтер, только .py."""
        from core.settings import get_linter_mode
        mode = get_linter_mode()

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
            self._show_check_error(e)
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
            messagebox.showerror(
                'Анализатор кода', msg, parent=self._gui.root)

    def _show_check_error(self, e):
        """Показать ошибку самой проверки (не кода)."""
        self._status.show_error(f'Ошибка проверки: {e}')
        messagebox.showerror(
            'Ошибка',
            f'Не удалось выполнить проверку:\n{e}',
            parent=self._gui.root,
        )
        self._update_buttons()

    def _format_linter_message(self, errors, summary) -> str:
        """Сформировать текст сообщения для messagebox."""
        lines = [
            f"Style: {summary.get('style', 0)}  " +
            f"Warning: {summary.get('warning', 0)}  " +
            f"Error: {summary.get('error', 0)}",
            ''
        ]
        for e in errors:
            lines.append(
                f"[{e['severity']}] {e['code']} {e['message']}"
                f" (стр. {e['line']})")
        return '\n'.join(lines)

    def _syntax_errors(self) -> list[str]:
        """Собрать список ошибок синтаксиса текущего файла."""
        from core.syntax_check import collect_editor_errors

        full_path = self._panel.get_full_path()
        if not full_path:
            return []

        text = self._panel._extract_body()
        rel_path = self._panel.get_rel_path() or 'файл'
        return collect_editor_errors(text, full_path, rel_path)

    def _syntax_block_message(self) -> str | None:
        """Барьер: syntax_check для simple, линтер для strict/soft."""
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
