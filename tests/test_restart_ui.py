# -*- coding: utf-8 -*-
"""Тесты ui/restart_ui.py: collect/apply RestartState.

Проверяем главное для P-WinError3: active_file_rel в state ВСЕГДА
относительно project_root (в т.ч. для файлов из vault — "vault/plans/..."),
поэтому apply_restart_state находит файл и не падает с WinError 3.

GUI не поднимаем: gui/panel/controller/notebook/root — фейки
с минимальным интерфейсом, который реально используется функциями.
project_root — pathlib.Path (как в живом приложении, ui/gui.py:52).
"""

import os
import tempfile
import unittest
from pathlib import Path

from core.restart.state import RestartState


# ---------------------------------------------------------------------------
# Фейки
# ---------------------------------------------------------------------------

class _FakeText:
    """Минимальный tk.Text для cursor_index/mark_set/see."""

    def __init__(self, index_value='1.0'):
        self._index_value = index_value
        self.marks = {}
        self.seen = []

    def index(self, what):
        return self._index_value

    def mark_set(self, mark, value):
        self.marks[mark] = value

    def see(self, value):
        self.seen.append(value)


class _FakePanel:
    """PreviewPanel-совместимый фейк (только используемые методы)."""

    def __init__(self, full_path, rel_path, yaml_meta=None):
        self._full_path = full_path
        self._rel_path = rel_path
        self._yaml_meta = yaml_meta or {}
        self.text = _FakeText()

    def get_full_path(self):
        return self._full_path

    def get_rel_path(self):
        return self._rel_path

    def get_yaml_meta(self):
        return self._yaml_meta


class _FakeNotebook:
    def __init__(self, active_index=0):
        self._active_index = active_index

    def select(self, *args):
        return str(self._active_index)

    def index(self, *args):
        return self._active_index


class _FakeRoot:
    def __init__(self, geometry='800x600+100+100'):
        self._geometry = geometry

    def geometry(self, *args):
        return self._geometry


class _FakeController:
    """EditableController-фейк: запоминает, что пришло в enter()."""

    def __init__(self):
        self.entered = None

    def enter(self, full_path, rel_path):
        self.entered = (full_path, rel_path)


class _FakeGui:
    def __init__(self, project_root, panel=None, notebook=None, root=None):
        # Как в живом GUI: ui/gui.py:52 — Path(...)
        self.project_root = Path(project_root)
        self.editor_panel = panel
        self.notebook = notebook if notebook is not None else _FakeNotebook()
        self.root = root if root is not None else _FakeRoot()


# ---------------------------------------------------------------------------
# Хелпер: создать файл в tmp
# ---------------------------------------------------------------------------

def _touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(b'')


# ---------------------------------------------------------------------------
# collect_restart_state
# ---------------------------------------------------------------------------

class CollectRestartStateTests(unittest.TestCase):
    """active_file_rel в state — относительно project_root."""

    def test_project_file_rel_is_project_relative(self):
        from ui.restart_ui import collect_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, 'plans', 'x.md')
            _touch(full)
            panel = _FakePanel(full, 'plans/x.md')
            gui = _FakeGui(tmp, panel=panel)

            state = collect_restart_state(gui)

            self.assertEqual(state.active_file_rel, 'plans/x.md')

    def test_vault_file_rel_gets_vault_prefix(self):
        """Ключевой кейс P-WinError3: VaultItem.rel_path — без 'vault/'."""
        from ui.restart_ui import collect_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, 'vault', 'plans', 'x.md')
            _touch(full)
            # rel_path, как его отдаёт VaultManager.list_items: без префикса.
            panel = _FakePanel(full, 'plans/x.md')
            gui = _FakeGui(tmp, panel=panel)

            state = collect_restart_state(gui)

            self.assertEqual(state.active_file_rel, 'vault/plans/x.md')

    def test_no_open_file_gives_none(self):
        from ui.restart_ui import collect_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            panel = _FakePanel(None, '')
            gui = _FakeGui(tmp, panel=panel)

            state = collect_restart_state(gui)

            self.assertIsNone(state.active_file_rel)
            self.assertIsNone(state.cursor_index)
            self.assertIsNone(state.yaml_meta)

    def test_cursor_and_yaml_preserved(self):
        from ui.restart_ui import collect_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, 'plans', 'x.md')
            _touch(full)
            panel = _FakePanel(full, 'plans/x.md', yaml_meta={'title': 'T'})
            panel.text = _FakeText(index_value='7.3')
            gui = _FakeGui(tmp, panel=panel)

            state = collect_restart_state(gui)

            self.assertEqual(state.cursor_index, '7.3')
            self.assertEqual(state.yaml_meta, {'title': 'T'})


# ---------------------------------------------------------------------------
# apply_restart_state
# ---------------------------------------------------------------------------

class ApplyRestartStateTests(unittest.TestCase):
    """apply_restart_state находит файл по active_file_rel от project_root."""

    def test_vault_file_is_found_and_entered(self):
        from ui.restart_ui import apply_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, 'vault', 'plans', 'x.md')
            _touch(full)

            panel = _FakePanel(None, '')
            controller = _FakeController()
            gui = _FakeGui(tmp, panel=panel)
            gui.editor_controller = controller

            state = RestartState(
                active_file_rel='vault/plans/x.md',
                cursor_index='3.1',
                yaml_meta=None,
                active_tab_index=0,
                geometry=None,
            )

            apply_restart_state(gui, state)

            self.assertIsNotNone(controller.entered)
            entered_full, entered_rel = controller.entered
            self.assertTrue(os.path.exists(entered_full))
            self.assertTrue(
                entered_full.endswith(os.path.join('vault', 'plans', 'x.md'))
            )
            self.assertEqual(entered_rel, 'vault/plans/x.md')
            self.assertEqual(panel.text.marks.get('insert'), '3.1')

    def test_project_file_is_found(self):
        from ui.restart_ui import apply_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            full = os.path.join(tmp, 'plans', 'y.md')
            _touch(full)

            panel = _FakePanel(None, '')
            controller = _FakeController()
            gui = _FakeGui(tmp, panel=panel)
            gui.editor_controller = controller

            state = RestartState(active_file_rel='plans/y.md')

            apply_restart_state(gui, state)

            self.assertIsNotNone(controller.entered)
            entered_full, entered_rel = controller.entered
            self.assertTrue(os.path.exists(entered_full))
            self.assertEqual(entered_rel, 'plans/y.md')

    def test_empty_state_is_noop(self):
        from ui.restart_ui import apply_restart_state
        with tempfile.TemporaryDirectory() as tmp:
            panel = _FakePanel(None, '')
            controller = _FakeController()
            gui = _FakeGui(tmp, panel=panel)
            gui.editor_controller = controller

            apply_restart_state(gui, RestartState())

            self.assertIsNone(controller.entered)


# ---------------------------------------------------------------------------
# round-trip state (без store — только dataclass)
# ---------------------------------------------------------------------------

class RestartStateRoundTripTests(unittest.TestCase):
    def test_vault_rel_survives_to_dict_from_dict(self):
        state = RestartState(
            active_file_rel='vault/plans/x.md',
            cursor_index='2.4',
            yaml_meta={'title': 'T'},
            active_tab_index=1,
            geometry='800x600+10+10',
        )
        restored = RestartState.from_dict(state.to_dict())
        self.assertEqual(restored.active_file_rel, 'vault/plans/x.md')
        self.assertEqual(restored.cursor_index, '2.4')
        self.assertEqual(restored.yaml_meta, {'title': 'T'})


if __name__ == '__main__':
    unittest.main()