# -*- coding: utf-8 -*-
"""Логика мягкой перезагрузки для NearlyGitAgent GUI.

Вынесено из ui/gui.py (рефакторинг 2026-10-23).

- on_restart(gui) — Ctrl+F5: барьер синтаксиса, save state,
  release_lock, destroy, restart;
- collect_restart_state(gui) — собрать RestartState;
- apply_restart_state(gui, state) — восстановить контекст;
- try_restore_state(app) — consume() и применить при старте.
"""

import os


def on_restart(gui):
    """Перезапустить приложение по Ctrl+F5.

    Перед рестартом — барьер синтаксиса для активного dirty-буфера.
    Если битый — окно ошибок, рестарт прерван, state не сохраняется.
    Если чисто — сохраняем буфер на диск, собираем RestartState,
    store.save, release_lock, root.destroy, launcher.restart.
    """
    from core.restart import store
    from core.restart.launcher import restart
    from core.single_instance import release_lock
    from ui.widgets.error_list_dialog import show_error_list

    panel = getattr(gui, 'editor_panel', None)
    controller = getattr(gui, 'editor_controller', None)

    # 1. Барьер синтаксиса для активного dirty-буфера
    if panel is not None and controller is not None and panel.is_modified():
        issues = controller._syntax_errors()
        if issues:
            show_error_list(
                gui.root,
                'Перезапуск невозможен',
                'Обнаружены синтаксические ошибки, перезапуск в '
                'данный момент невозможен. Исправьте синтаксис '
                'в указанных файлах и повторите попытку.',
                list(issues),
            )
            return
        # Чисто — сохранить активный буфер на диск
        ok, err = panel.save_to_disk()
        if not ok:
            show_error_list(
                gui.root,
                'Перезапуск невозможен',
                f'Не удалось сохранить файл: {err}',
                [],
            )
            return

    # 2. Собрать state
    state = collect_restart_state(gui)

    # 3. Сохранить state
    try:
        store.save(state)
    except OSError as e:
        gui.notify(f'restart: state не сохранён: {e}', kind='error')

    # 3.5 Освободить lock, чтобы новый процесс взял его заново
    try:
        release_lock(gui.project_root)
    except Exception:
        pass

    # 4. Уничтожить окно и перезапустить
    gui.root.destroy()
    restart()


def collect_restart_state(gui):
    """Собрать RestartState из текущего состояния GUI.

    active_file_rel ВСЕГДА относительно project_root (в т.ч. для файлов
    из vault: "vault/plans/..."), иначе apply_restart_state не найдёт
    файл: panel.get_rel_path() для vault-файлов отдаёт путь относительно
    vault_root (без префикса "vault/").
    """
    from core.restart.state import RestartState

    panel = getattr(gui, 'editor_panel', None)
    notebook = getattr(gui, 'notebook', None)
    root = getattr(gui, 'root', None)

    active_file_rel = None
    cursor_index = None
    yaml_meta = None
    full_path = panel.get_full_path() if panel is not None else None
    if full_path:
        try:
            active_file_rel = os.path.relpath(full_path, gui.project_root)
        except ValueError:
            # Разные диски (Windows) — откат на прежнее поведение.
            active_file_rel = panel.get_rel_path()
        if active_file_rel:
            active_file_rel = active_file_rel.replace(os.sep, '/')
        try:
            cursor_index = panel.text.index('insert')
        except Exception:
            cursor_index = None
        yaml_meta = panel.get_yaml_meta() or None

    active_tab_index = 0
    if notebook is not None:
        try:
            active_tab_index = notebook.index(notebook.select())
        except Exception:
            active_tab_index = 0

    geometry = None
    if root is not None:
        try:
            geometry = root.geometry()
        except Exception:
            geometry = None

    return RestartState(
        active_file_rel=active_file_rel,
        cursor_index=cursor_index,
        yaml_meta=yaml_meta,
        active_tab_index=active_tab_index,
        geometry=geometry,
    )


def apply_restart_state(gui, state):
    """Применить RestartState после старта: геометрия, вкладка, файл, курсор."""
    # Геометрия
    if state.geometry:
        try:
            gui.root.geometry(state.geometry)
        except Exception:
            pass

    # Активная вкладка
    if gui.notebook is not None:
        try:
            gui.notebook.select(state.active_tab_index)
        except Exception:
            pass

    # Активный файл + курсор
    if state.active_file_rel:
        panel = getattr(gui, 'editor_panel', None)
        controller = getattr(gui, 'editor_controller', None)
        if panel is not None and controller is not None:
            full_path = str(gui.project_root / state.active_file_rel)
            try:
                controller.enter(full_path, state.active_file_rel)
            except Exception:
                return
            if state.cursor_index:
                try:
                    panel.text.mark_set('insert', state.cursor_index)
                    panel.text.see(state.cursor_index)
                except Exception:
                    pass


def try_restore_state(app):
    """Попробовать восстановить состояние после рестарта."""
    try:
        from core.restart import store
        state = store.consume()
    except Exception:
        return
    if state is None:
        return
    try:
        apply_restart_state(app, state)
    except Exception:
        pass