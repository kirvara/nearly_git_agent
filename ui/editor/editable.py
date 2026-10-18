# -*- coding: utf-8 -*-
"""Сборщик режима редактирования для вкладки «Редактор».

EditableController связывает модули редактора:
    EditorToolbar  — кнопки Сохранить / Отменить / Закрыть / Поиск
    PreviewPanel   — панель текста (редактирование, undo, modified)
    StatusEdit     — статус-бар

Логика — в модулях. Здесь только «клей»: колбэки кнопок,
подписка на изменения панели, расчёт состояний кнопок.

Что делает сейчас:
    enter(full_path, rel_path) — открыть файл в editable.
    save()                     — сохранить на диск.
    undo()                     — отменить последнее изменение.
    exit()                     — закрыть файл (с диалогом при изменениях).
    close_without_save()       — сбросить панель и вернуться на «Файлы».
    try_close_for_mode_switch()— закрыть файл перед сменой режима (Проект/Vault).
    _on_modified_change()      — обновить состояние кнопок.
"""

import tkinter as tk
from tkinter import messagebox


class EditableController:
    """Сборщик режима редактирования.

    Использование:
        ctrl = EditableController(toolbar, panel, status, gui)
        ctrl.wire()                       # подключить колбэки
        ctrl.enter(full_path, rel_path)   # открыть файл
    """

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
        """Подключить колбэки кнопок и подписку на изменения панели.

        Вызывается один раз после создания.
        """
        if self._wired:
            return
        self._wired = True

        # Кнопки тулбара → методы контроллера.
        self._toolbar.btn_save.config(command=self.save)
        self._toolbar.btn_undo.config(command=self.undo)
        self._toolbar.btn_close.config(command=self.exit)

        # Панель → контроллер (изменение текста).
        self._panel.set_on_modified_change(self._on_modified_change)

        # Стартовое состояние кнопок.
        self._update_buttons()

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def enter(self, full_path, rel_path):
        """Открыть файл в режиме редактирования."""
        self._panel.show_file(full_path, rel_path)
        self._panel.set_editable(True)
        self._status.show_editing(rel_path)
        self._update_buttons()

    def save(self):
        """Сохранить текущее содержимое на диск."""
        ok, error = self._panel.save_to_disk()

        if ok:
            self._status.show_text('Сохранено')
        else:
            self._status.show_error(error or 'Не удалось сохранить')

        self._update_buttons()

    def undo(self):
        """Отменить последнее изменение."""
        self._panel.undo()
        self._update_buttons()

    def exit(self):
        """Закрыть файл. При наличии изменений — спросить пользователя.

        Диалог: Да / Нет / Отмена (системные кнопки messagebox).
        Текст сообщения расшифровывает, что делает каждая кнопка:
            Да      — сохранить
            Нет     — выйти без сохранения
            Отмена  — вернуться в редактор
        """
        if not self._panel.get_full_path():
            # Файл не открыт — просто вернуться на «Файлы».
            self._return_to_files()
            return

        if not self._panel.is_modified():
            # Нечего терять — закрываем без диалога.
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
            # Отмена — ничего не делаем.
            return

        if answer:
            # Да — сохранить.
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(error or 'Не удалось сохранить')
                self._update_buttons()
                return
            self._status.show_text('Сохранено')
            self.close_without_save()
            return

        # Нет — выйти без сохранения.
        self.close_without_save()

    def try_close_for_mode_switch(self):
        """Закрыть файл перед сменой режима (Проект/Vault).
        
        Возвращает True, если можно переключаться (файл сохранён / нет изменений).
        Возвращает False, если пользователь нажал «Отмена».
        """
        if not self._panel.get_full_path():
            return True  # файл не открыт — можно переключать
            
        if not self._panel.is_modified():
            self._panel.close_file()  # без диалога
            self._status.show_text('Готов')
            self._update_buttons()
            return True
            
        # Есть изменения — диалог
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
            return False  # Отмена
            
        if answer:
            ok, error = self._panel.save_to_disk()
            if not ok:
                self._status.show_error(error or 'Не удалось сохранить')
                self._update_buttons()
                return False
            self._status.show_text('Сохранено')
            
        self._panel.close_file()
        self._update_buttons()
        return True

    def close_without_save(self):
        """Сбросить панель и вернуться на вкладку «Файлы».

        Кнопки редактора — серые, статус — «Готов».
        """
        self._panel.close_file()
        self._status.show_text('Готов')
        self._update_buttons()
        self._return_to_files()

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    def _return_to_files(self):
        """Переключить Notebook на вкладку «Файлы»."""
        try:
            self._gui.notebook.select(self._gui.tab_files)
        except Exception:
            pass

    def _on_modified_change(self, changed):
        """Колбэк от панели: текст изменился.

        changed=True — есть изменения относительно оригинала.
        Обновляем состояния кнопок.
        """
        self._update_buttons()

    def _update_buttons(self):
        """Пересчитать состояния кнопок по состоянию панели.

        Матрица:
            файл не открыт         → всё серое
            открыт, без изменений  → [✗ Закрыть] активна, остальное серое
            открыт, есть изменения → Сохранить, Отменить, Закрыть активны
            отменил всё            → Сохранить и Отменить серые,
                                     Закрыть активна
        """
        modified = self._panel.is_modified()
        can_undo = self._panel.can_undo()
        has_file = bool(self._panel.get_full_path())

        self._toolbar.set_save_enabled(modified)
        self._toolbar.set_undo_enabled(can_undo)
        self._toolbar.set_close_enabled(has_file)