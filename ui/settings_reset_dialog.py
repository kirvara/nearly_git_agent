# -*- coding: utf-8 -*-
"""Диалог сброса всех настроек к значениям по умолчанию."""

import tkinter as tk
from tkinter import messagebox

from core import settings as app_settings


def open_reset_settings_dialog(gui):
    """Открыть подтверждение сброса всех настроек."""
    # В Tkinter проще использовать стандартный messagebox для такого действия
    if not messagebox.askyesno(
        'Сброс настроек',
        'Вы уверены, что хотите сбросить ВСЕ настройки (включая коммит, архивацию и интерфейс) '
        'к значениям по умолчанию?',
        parent=gui.root
    ):
        return

    gui.settings_data = dict(app_settings.DEFAULT_SETTINGS)
    app_settings.save_settings(gui.settings_data)

    # Мгновенно применяем изменения, которые влияют на UI
    if hasattr(gui, 'files_tree_widget'):
        try:
            gui.files_tree_widget.apply_show_hidden(gui.settings_data['files_show_hidden'])
        except Exception:
            pass

    # Обновляем старую вкладку "Настройки" (пока она существует)
    from ui.settings_tab import _reset_to_defaults
    # _reset_to_defaults внутри тоже спрашивает подтверждение, 
    # поэтому мы не можем его вызвать напрямую. 
    # Вместо этого просто пересоздадим данные, как это делал старый код.
    # (После удаления вкладки этот блок можно будет убрать).
    
    messagebox.showinfo(
        'Готово', 
        'Все настройки сброшены к умолчанию.\n'
        'Если какие-то окна уже открыты, перезапустите их для отображения новых значений.',
        parent=gui.root
    )