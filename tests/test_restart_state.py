"""Тесты RestartState: сериализация и терпимость к мусору."""

import unittest

from core.restart.state import RestartState, SCHEMA_VERSION


class RestartStateTest(unittest.TestCase):

    def test_default_state(self):
        s = RestartState()
        self.assertEqual(s.schema_version, SCHEMA_VERSION)
        self.assertIsNone(s.active_file_rel)
        self.assertIsNone(s.cursor_index)
        self.assertIsNone(s.yaml_meta)
        self.assertEqual(s.active_tab_index, 0)
        self.assertIsNone(s.geometry)
        self.assertEqual(s.extra, {})

    def test_round_trip(self):
        s = RestartState(
            active_file_rel="tests/foo.py",
            cursor_index="12.5",
            yaml_meta={"title": "T", "category": "plans"},
            active_tab_index=3,
            geometry="1200x800+10+20",
        )
        d = s.to_dict()
        restored = RestartState.from_dict(d)
        self.assertEqual(restored, s)

    def test_from_dict_none(self):
        self.assertEqual(RestartState.from_dict(None), RestartState())

    def test_from_dict_extra_keys(self):
        d = {
            "schema_version": SCHEMA_VERSION,
            "active_file_rel": "a.py",
            "cursor_index": "1.0",
            "yaml_meta": None,
            "active_tab_index": 0,
            "geometry": None,
            "extra": {},
            "unknown_key": "ignore me",
        }
        s = RestartState.from_dict(d)
        self.assertEqual(s.active_file_rel, "a.py")

    def test_from_dict_missing_keys(self):
        d = {"schema_version": SCHEMA_VERSION}
        s = RestartState.from_dict(d)
        self.assertIsNone(s.active_file_rel)
        self.assertEqual(s.active_tab_index, 0)

    def test_from_dict_bad_version(self):
        d = {"schema_version": 999, "active_file_rel": "a.py"}
        s = RestartState.from_dict(d)
        self.assertEqual(s, RestartState())

    def test_from_dict_bad_types(self):
        d = {
            "schema_version": SCHEMA_VERSION,
            "active_file_rel": 42,
            "cursor_index": [1, 2],
            "yaml_meta": "not a dict",
            "active_tab_index": "not-int",
            "geometry": {"x": 1},
            "extra": "nope",
        }
        s = RestartState.from_dict(d)
        self.assertIsNone(s.active_file_rel)
        self.assertIsNone(s.cursor_index)
        self.assertIsNone(s.yaml_meta)
        self.assertEqual(s.active_tab_index, 0)
        self.assertIsNone(s.geometry)
        self.assertEqual(s.extra, {})


if __name__ == "__main__":
    unittest.main()