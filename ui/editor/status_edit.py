"""
Управление статус-баром для подсистемы редактора.

StatusEdit — тонкая обёртка над gui.status_bar.
Пишет метаданные файла, состояние редактирования, ошибки.
"""


# Пресеты текстов статус-бара.
DEFAULT_TEXT = 'Готов'
EDITED_PREFIX = 'Редактирование'
ERROR_PREFIX = 'Ошибка'


class StatusEdit:
    """Управляет текстом статус-бара.

    Использование:
        st = StatusEdit(gui)
        st.show_file_meta({'rel_path': 'core/x.py',
                           'encoding': 'utf-8',
                           'size': 1234})
        st.show_editing('core/x.py')
        st.show_default()
    """

    def __init__(self, gui):
        self._gui = gui

    # ------------------------------------------------------------------
    # Публичные методы
    # ------------------------------------------------------------------

    def show_default(self):
        """Вернуть статус-бар в исходное состояние."""
        self._set(DEFAULT_TEXT)

    def show_file_meta(self, meta):
        """Показать метаданные файла: путь [кодировка, размер].

        meta — словарь с ключами rel_path, encoding, size.
        Если meta is None — сброс в DEFAULT.
        """
        if not meta:
            self.show_default()
            return

        rel_path = meta.get('rel_path', '')
        encoding = meta.get('encoding', '')
        size = meta.get('size', 0)

        text = f'{rel_path} [{encoding}, {size} байт]'
        self._set(text)

    def show_editing(self, rel_path):
        """Показать, что идёт редактирование файла."""
        self._set(f'{EDITED_PREFIX}: {rel_path}')

    def show_error(self, message):
        """Показать ошибку в статус-баре."""
        self._set(f'{ERROR_PREFIX}: {message}')

    def show_text(self, text):
        """Показать произвольный текст (для разовых сообщений)."""
        self._set(text)

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------

    def _set(self, text):
        """Записать текст в статус-бар gui."""
        try:
            self._gui.status_bar.config(text=text)
        except Exception:
            # status_bar может отсутствовать (например, в тестах)
            pass