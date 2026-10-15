"""
Превью файла (только чтение) для встроенного редактора.

Класс PreviewPanel: Frame + Text + скролл + теги.
Использует decode_bytes из ui.editor.coding.

Перенесено из files_tab.py (шаг 0.3).
"""

import os
import tkinter as tk
from tkinter import ttk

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
        panel = PreviewPanel(parent, root=gui.root)
        paned.add(panel.widget, minsize=200)
        panel.set_text('Выберите файл...', tag='dim')
        panel.show_file(full_path, rel_path)
    """

    def __init__(self, parent, root):
        self._root = root

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Text ---
        self.text = tk.Text(
            self.frame,
            font=('Consolas', 10),
            wrap=tk.NONE,
            bg='#2c3e50',
            fg='#ecf0f1',
            insertbackground='white',
            padx=8, pady=8, bd=0,
            highlightthickness=0,
            state=tk.DISABLED,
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

        # --- Копирование/выделение ---
        attach_copy_select_bindings(self.text, root)

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки в paned."""
        return self.frame

    def clear(self):
        """Очистить панель."""
        self.text.config(state=tk.NORMAL)
        self.text.delete('1.0', tk.END)
        self.text.config(state=tk.DISABLED)

    def set_text(self, text, tag=None):
        """Показать произвольный текст (подсказка, ошибка)."""
        self.text.config(state=tk.NORMAL)
        self.text.delete('1.0', tk.END)
        if tag:
            self.text.insert(tk.END, text, tag)
        else:
            self.text.insert(tk.END, text)
        self.text.config(state=tk.DISABLED)

    def show_file(self, full_path, rel_path):
        """Прочитать файл с ограничениями и показать в панели."""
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

        self.text.config(state=tk.NORMAL)
        self.text.delete('1.0', tk.END)
        self.text.insert(tk.END, header + '\n', 'path')
        self.text.insert(tk.END, '─' * 60 + '\n', 'dim')
        self.text.insert(tk.END, body)
        self.text.see('1.0')
        self.text.config(state=tk.DISABLED)