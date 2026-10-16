"""
Превью файла (только чтение + редактирование) для встроенного редактора.

Класс PreviewPanel: Frame + Text + скролл + теги.
Использует decode_bytes из ui.editor.coding.

Read-only реализован через state=NORMAL + блокировку <Key>
(возврат 'break'). Это даёт выделение мышью, фокус и работу
Ctrl+C / Ctrl+A, при этом печатать нельзя.

Возможности:
- read-only: показать содержимое файла.
- editable: переключение в режим редактирования (set_editable).
- отслеживание изменений: is_modified, can_undo, undo.
- откат к прочитанному: reset_to_original.
- callback on_modified_change(changed: bool) — при изменениях.
- сохранение на диск: save_to_disk() через core.editor_io.
- закрытие файла: close_file().

Перенесено из files_tab.py (шаг 0.3).
Расширено методами редактирования (шаг 1.3a).
Read-only через NORMAL + Key-блокировку (шаг 1.3a-fix).
Запоминание пути и кодировки + save_to_disk (шаг 1.4.3).
can_undo через is_modified (шаг 1.4.6).
close_file() для возврата на «Файлы» (шаг 1.4.7).
_extract_body() срезает хвостовой \n от tk.Text.get (шаг 1.4.7-fix).
"""

import os
import tkinter as tk
from tkinter import ttk

from core.editor_io import write_text
from ui.editor.coding import decode_bytes
from ui.text_helpers import attach_copy_select_bindings


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

PREVIEW_MAX_BYTES = 1024 * 1024      # 1 МБ
PREVIEW_MAX_LINES = 10_000


# ---------------------------------------------------------------------------
# Класс
# ---------------------------------------------------------------------------

class PreviewPanel:
    """Панель превью: показывает содержимое файла или текст-подсказку.

    Использование:
        panel = PreviewPanel(parent, root=gui.root,
                             on_modified_change=...)
        paned.add(panel.widget, minsize=200)
        panel.set_text('Выберите файл...', tag='dim')
        panel.show_file(full_path, rel_path)
        ok, err = panel.save_to_disk()
    """

    def __init__(self, parent, root, on_modified_change=None):
        self._root = root
        self._on_modified_change = on_modified_change
        self._original_text = ''
        self._editable = False

        # Метаданные открытого файла (для сохранения).
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Text ---
        # Изначально state=NORMAL. Read-only обеспечивается через
        # блокировку <Key> (см. _apply_readonly). Это нужно, чтобы
        # виджет брал фокус, выделял текст мышью и работали Ctrl+C/Ctrl+A.
        self.text = tk.Text(
            self.frame,
            font=('Consolas', 10),
            wrap=tk.NONE,
            bg='#2c3e50',
            fg='#ecf0f1',
            insertbackground='white',
            padx=8, pady=8, bd=0,
            highlightthickness=0,
            state=tk.NORMAL,
            undo=True,
            autoseparators=True,
            maxundo=-1,
        )
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # --- Скролл ---
        self.scroll_y = ttk.Scrollbar(self.frame, orient=tk.VERTICAL,
                                      command=self.text.yview)
        self.scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.config(yscrollcommand=self.scroll_y.set)

        # --- Теги ---
        self.text.tag_config('dim', foreground='#95a5a6')
        self.text.tag_config('info', foreground='#3498db')
        self.text.tag_config('warn', foreground='#f39c12')
        self.text.tag_config('path', foreground='#2ecc71')

        # --- Копирование/выделение (Ctrl+C, Ctrl+A) ---
        attach_copy_select_bindings(self.text, root)

        # --- Отслеживание изменений (для editable) ---
        self.text.bind('<KeyRelease>', self._on_text_changed)
        self.text.bind('<ButtonRelease-1>', self._on_text_changed)

        # Стартовое состояние — read-only.
        self._apply_readonly()

    # ------------------------------------------------------------------
    # Публичный интерфейс: виджет
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки в paned."""
        return self.frame

    # ------------------------------------------------------------------
    # Публичный интерфейс: метаданные файла
    # ------------------------------------------------------------------

    def get_full_path(self):
        """Полный путь открытого файла (None, если ничего не открыто)."""
        return self._full_path

    def get_rel_path(self):
        """Относительный путь открытого файла ('' — если ничего)."""
        return self._rel_path

    def get_encoding(self):
        """Кодировка открытого файла ('utf-8' по умолчанию)."""
        return self._encoding

    # ------------------------------------------------------------------
    # Публичный интерфейс: содержимое
    # ------------------------------------------------------------------

    def clear(self):
        """Очистить панель."""
        self.text.delete('1.0', tk.END)
        self._original_text = ''
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        self._apply_readonly()

    def set_text(self, text, tag=None):
        """Показать произвольный текст (подсказка, ошибка).

        Сбрасывает оригинал и метаданные — для не-файловых сообщений.
        """
        self.text.delete('1.0', tk.END)
        if tag:
            self.text.insert(tk.END, text, tag)
        else:
            self.text.insert(tk.END, text)
        self._original_text = self.get_content().rstrip('\n')
        self._full_path = None
        self._rel_path = ''
        self._apply_readonly()

    def get_content(self):
        """Текущее содержимое панели (строка)."""
        return self.text.get('1.0', tk.END)

    def show_file(self, full_path, rel_path):
        """Прочитать файл с ограничениями и показать в панели.

        Как и раньше — с шапкой (путь, кодировка, размер).
        Шапка переедет в статус-бар на шаге 1.3c.
        """
        try:
            size = os.path.getsize(full_path)
        except OSError as e:
            self.set_text(
                f'Не удалось получить размер файла:\n{e}\n',
                tag='warn',
            )
            return

        if size > PREVIEW_MAX_BYTES:
            self.set_text(
                f'Файл слишком большой для просмотра: '
                f'{size / 1024 / 1024:.1f} МБ\n'
                f'Лимит: {PREVIEW_MAX_BYTES // 1024 // 1024} МБ.\n',
                tag='warn',
            )
            return

        try:
            with open(full_path, 'rb') as f:
                raw = f.read(PREVIEW_MAX_BYTES)
        except OSError as e:
            self.set_text(f'Не удалось прочитать файл:\n{e}\n', tag='warn')
            return

        text, encoding = decode_bytes(raw)

        if text is None:
            self.set_text(
                'Не удалось определить кодировку файла.\n'
                'Файл не является текстовым (или повреждена кодировка).\n',
                tag='warn',
            )
            return

        # Обрезаем по строкам
        lines = text.splitlines()
        truncated = False
        if len(lines) > PREVIEW_MAX_LINES:
            lines = lines[:PREVIEW_MAX_LINES]
            truncated = True

        body = '\n'.join(lines)

        # Шапка
        header = f'{rel_path}  [{encoding}, {size} байт]'
        if encoding == 'cp1251':
            header += '  (может быть неверно)'
        if truncated:
            header += f'  (показаны первые {PREVIEW_MAX_LINES} строк)'

        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, header + '\n', 'path')
        self.text.insert(tk.END, '─' * 60 + '\n', 'dim')
        self.text.insert(tk.END, body)
        self.text.see('1.0')

        # Оригинал — то, что прочитали (без шапки, только body).
        self._original_text = body
        self._reset_undo()
        self._apply_readonly()

        # Метаданные для сохранения.
        self._full_path = full_path
        self._rel_path = rel_path
        self._encoding = encoding or 'utf-8'

    # ------------------------------------------------------------------
    # Публичный интерфейс: редактирование
    # ------------------------------------------------------------------

    def set_editable(self, editable):
        """Включить/выключить режим редактирования."""
        self._editable = bool(editable)
        if self._editable:
            self._apply_editable()
        else:
            self._apply_readonly()
        self._notify_modified()

    def is_editable(self):
        """Режим редактирования включён?"""
        return self._editable

    def is_modified(self):
        """Содержимое отличается от оригинала?"""
        if not self._original_text:
            return False
        current = self._extract_body()
        return current != self._original_text

    def can_undo(self):
        """Есть что отменять?

        У tkinter Text нет метода edit_can_undo(), поэтому
        считаем, что отменять есть что, если текст отличается
        от оригинала (is_modified).
        """
        return self.is_modified()

    def undo(self):
        """Отменить последнее изменение."""
        try:
            self.text.edit_undo()
        except tk.TclError:
            pass
        self._notify_modified()

    def reset_to_original(self):
        """Вернуть содержимое к прочитанному оригиналу."""
        if not self._original_text:
            return
        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, self._original_text)
        self._reset_undo()
        if self._editable:
            self._apply_editable()
        else:
            self._apply_readonly()
        self._notify_modified()

    # ------------------------------------------------------------------
    # Публичный интерфейс: сохранение
    # ------------------------------------------------------------------

    def save_to_disk(self):
        """Сохранить текущее содержимое в файл.

        Возвращает (ok, error):
            ok=True,  error=None   — успех;
            ok=False, error=<текст> — ошибка.

        Если файл не открыт — (False, 'Файл не открыт').
        При успехе оригинал обновляется, undo сбрасывается,
        is_modified() возвращает False.
        """
        if not self._full_path:
            return False, 'Файл не открыт'

        text = self._extract_body()

        ok, error = write_text(self._full_path, text, self._encoding)
        if not ok:
            return False, error

        # Обновляем оригинал — теперь это текущий текст.
        self._original_text = text
        self._reset_undo()
        self._notify_modified()
        return True, None

    def close_file(self):
        """Закрыть текущий файл: сбросить метаданные и вернуть read-only.

        Панель остаётся существовать, но:
            _full_path = None
            _rel_path  = ''
            _encoding  = 'utf-8'
            _editable  = False
            _original_text = ''
        Содержимое очищается, состояние — read-only,
        подписчик уведомляется (is_modified → False).
        """
        self.text.delete('1.0', tk.END)
        self._original_text = ''
        self._full_path = None
        self._rel_path = ''
        self._encoding = 'utf-8'
        self._editable = False
        self._apply_readonly()
        self._notify_modified()

    def set_on_modified_change(self, callback):
        """Назначить колбэк изменения текста.

        Вызывается при любом изменении текста (и при set_editable).
        callback(changed: bool).
        """
        self._on_modified_change = callback

    # ------------------------------------------------------------------
    # Внутреннее: режимы
    # ------------------------------------------------------------------

    def _apply_readonly(self):
        """Read-only: NORMAL + блокировка ввода с клавиатуры.

        NORMAL нужен, чтобы виджет брал фокус, выделял мышью
        и работали Ctrl+C / Ctrl+A. Ввод блокируется <Key> -> 'break'.
        """
        self.text.config(state=tk.NORMAL)
        self.text.bind('<Key>', lambda e: 'break')

    def _apply_editable(self):
        """Editable: NORMAL + снятие блокировки ввода."""
        self.text.config(state=tk.NORMAL)
        self.text.unbind('<Key>')

    # ------------------------------------------------------------------
    # Внутреннее: изменения
    # ------------------------------------------------------------------

    def _extract_body(self):
        """Извлечь текст без шапки (для сравнения с оригиналом).

        Шапка пока есть (до 1.3c), поэтому при редактировании её
        надо игнорировать. Пока — простая эвристика: тело идёт
        после второй строки (шапка + разделитель).

        tk.Text.get('1.0', END) всегда добавляет хвостовой '\\n',
        поэтому срезаем его через rstrip('\\n') — иначе is_modified()
        даёт True сразу после открытия файла.
        """
        content = self.text.get('1.0', tk.END)
        # Если первая строка содержит '[' и ']' — это шапка.
        lines = content.split('\n')
        if lines and '[' in lines[0] and ']' in lines[0]:
            # Пропускаем шапку и разделитель (2 строки).
            return '\n'.join(lines[2:]).rstrip('\n')
        return content.rstrip('\n')

    def _reset_undo(self):
        """Сбросить стек undo/redo."""
        try:
            self.text.edit_reset()
            self.text.edit_modified(False)
        except tk.TclError:
            pass

    def _on_text_changed(self, event=None):
        """Текст изменился — уведомить подписчика."""
        if not self._editable:
            return
        self._notify_modified()

    def _notify_modified(self):
        """Сообщить подписчику о текущем состоянии modified."""
        if self._on_modified_change:
            try:
                self._on_modified_change(self.is_modified())
            except Exception:
                pass