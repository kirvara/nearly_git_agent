# -*- coding: utf-8 -*-
"""Сборщик режима редактирования для вкладки «Редактор».

EditableController связывает три модуля редактора:
    EditorToolbar  — кнопки Сохранить / Отменить / Закрыть / Поиск
    PreviewPanel   — панель текста (редактирование, undo, modified)
    StatusEdit     — статус-бар

Логика — в модулях. Здесь только «клей»: колбэки кнопок,
подписка на изменения панели, расчёт состояний кнопок.

Что делает сейчас:
    enter(full_path, rel_path) — открыть файл в editable.
    save()                     — сохранить на диск.
    undo()                     — отменить последнее изменение.
    _on_modified_change()      — обновить состояние кнопок.

Что НЕ делает (следующие шаги):
    exit() с диалогом, close_without_save() — задача 1.4.6.
    Кнопка [✗ Закрыть] остаётся серой.
"""


class EditableController:
    """Сборщик режима редактирования.

    Использование:
        ctrl = EditableController(toolbar, panel, status)
        ctrl.wire()                       # подключить колбэки
        ctrl.enter(full_path, rel_path)   # открыть файл
    """

    def __init__(self, toolbar, panel, status):
        self._toolbar = toolbar
        self._panel = panel
        self._status = status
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
        # [✗ Закрыть] пока не подключаем — задача 1.4.6.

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

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    def _on_modified_change(self, changed):
        """Колбэк от панели: текст изменился.

        changed=True — есть изменения относительно оригинала.
        Обновляем состояния кнопок.
        """
        self._update_buttons()

    def _update_buttons(self):
        """Пересчитать состояния кнопок по состоянию панели.

        Матрица (см. задачу 1.4.4):
            файл не открыт      → всё серое
            открыт, без изменений → всё серое
            открыт, есть изменения → Сохранить и Отменить активны
            отменил всё          → Сохранить и Отменить серые

        Кнопка [✗ Закрыть] остаётся серой — задача 1.4.6.
        """
        modified = self._panel.is_modified()
        can_undo = self._panel.can_undo()

        self._toolbar.set_save_enabled(modified)
        self._toolbar.set_undo_enabled(can_undo)
        self._toolbar.set_close_enabled(False)