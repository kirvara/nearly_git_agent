# -*- coding: utf-8 -*-
"""Таймер архивации для NearlyGitAgent GUI.

Вынесено из ui/gui.py (рефакторинг 2026-10-23).

Состояние таймера хранится в gui:
- gui._archive_timer_id (id from root.after);
- gui._archive_snooze_until (timestamp);
- gui._archive_empty_ticks (int);
- gui._archive_ticks_since_check (int).

Функции:
- schedule_archive_tick(gui) — запланировать следующий тик (60 сек);
- archive_tick(gui) — тик таймера (проверить, не пора ли архивировать);
- show_archive_timer_dialog(gui, minutes_since) — диалог с тремя кнопками.
"""

import time
import tkinter as tk


def schedule_archive_tick(gui):
    """Запланировать следующий тик таймера архивации (60 сек)."""
    gui._archive_timer_id = gui.root.after(60_000, lambda: archive_tick(gui))


def archive_tick(gui):
    """Тик таймера: проверить, не пора ли предложить архивацию."""
    from datetime import datetime

    from core import settings as app_settings
    from core.archive import should_archive
    from core.archive_schedule import next_empty_ticks, should_skip_tick
    from core.files import get_changed_files

    try:
        if not gui.settings_data.get('archive_enabled', False):
            schedule_archive_tick(gui)
            return

        if time.time() < gui._archive_snooze_until:
            schedule_archive_tick(gui)
            return

        if gui.agent.busy:
            schedule_archive_tick(gui)
            return

        # Back-off: если недавние проверки были пустыми,
        # пропускаем этот тик, чтобы не дёргать git зря.
        if should_skip_tick(
                gui._archive_empty_ticks,
                gui._archive_ticks_since_check):
            gui._archive_ticks_since_check += 1
            schedule_archive_tick(gui)
            return

        gui._archive_ticks_since_check = 0

        files = get_changed_files(gui.agent.cwd)
        gui._archive_empty_ticks = next_empty_ticks(
            gui._archive_empty_ticks, not files
        )

        reason = should_archive(files, gui.settings_data,
                                now=datetime.now())
        if reason is None:
            schedule_archive_tick(gui)
            return

        last_ts = gui.settings_data.get('last_archive_time', 0) or 0
        if last_ts > 0:
            minutes_since = int((time.time() - last_ts) / 60)
        else:
            minutes_since = 0

        answer = show_archive_timer_dialog(gui, minutes_since)

        if answer == 'do':
            from core.archive import ArchiveReason
            from core.archive_flow import do_archive_once
            project_root = gui.agent.cwd or ""
            settings_snapshot = dict(gui.settings_data)
            try:
                result = do_archive_once(
                    project_root,
                    settings_snapshot,
                    ArchiveReason.TIMER,
                )
            except Exception as e:
                gui.notify(f"Ошибка архивации: {e}", kind="error")
                result = None
                                  
            if result is not None:
                # Синхронизировать last_archive_time в памяти:
                # do_archive_once обновляет только settings_snapshot
                # (копию), gui.settings_data — старый.
                if result.stage in ('done', 'cloud', 'empty'):
                    gui.settings_data['last_archive_time'] = time.time()

                from ui.git.git_archive import (
                    on_archive_result,
                    show_pc_cloud_error,
                    show_syntax_block,
                )
                if result.stage == 'syntax':
                    show_syntax_block(gui, result)
                elif result.stage in ('pc', 'cloud'):
                    show_pc_cloud_error(gui, result)
                elif result.stage == 'done':
                    on_archive_result(gui, result)

        elif answer == 'snooze':
            snooze_min = int(gui.settings_data.get('archive_snooze_minutes', 15))
            gui._archive_snooze_until = time.time() + snooze_min * 60
        elif answer == 'never':
            gui.settings_data['archive_enabled'] = False
            try:
                app_settings.save_settings(gui.settings_data)
            except Exception:
                pass

    except Exception as e:
        try:
            gui.notify(f'Ошибка таймера архивации: {e}', kind='error')
        except Exception:
            pass

    schedule_archive_tick(gui)


def show_archive_timer_dialog(gui, minutes_since):
    """Диалог таймера: Сделать / Отложить N мин / Больше не спрашивать."""
    dialog = tk.Toplevel(gui.root)
    dialog.title('Архивация')
    dialog.geometry('460x200')
    dialog.resizable(False, False)
    dialog.transient(gui.root)
    dialog.grab_set()
    dialog.configure(bg='#ecf0f1')

    result = {'answer': 'snooze'}

    if minutes_since > 0:
        question = f'Работа не архивировалась {minutes_since} мин.'
    else:
        question = 'Работа ещё не архивировалась.'

    tk.Label(
        dialog,
        text=question,
        font=('Segoe UI', 11),
        bg='#ecf0f1',
        fg='#2c3e50',
    ).pack(pady=(20, 5))

    tk.Label(
        dialog,
        text='Создать архив изменений?',
        font=('Segoe UI', 11, 'bold'),
        bg='#ecf0f1',
        fg='#2c3e50',
    ).pack(pady=(0, 20))

    btn_frame = tk.Frame(dialog, bg='#ecf0f1')
    btn_frame.pack(pady=10)

    def close(answer):
        result['answer'] = answer
        dialog.destroy()

    tk.Button(
        btn_frame,
        text='Сделать',
        command=lambda: close('do'),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#229954',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text=f'Отложить {gui.settings_data.get("archive_snooze_minutes", 15)} мин',
        command=lambda: close('snooze'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#2980b9',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text='Больше не спрашивать',
        command=lambda: close('never'),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#7f8c8d',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    dialog.protocol('WM_DELETE_WINDOW', lambda: close('snooze'))
    dialog.bind('<Return>', lambda e: close('do'))
    dialog.bind('<Escape>', lambda e: close('snooze'))

    dialog.wait_window()
    return result['answer']