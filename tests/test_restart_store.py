"""Тесты store: атомарное сохранение и потребление state-файла."""

import tempfile
import unittest
from pathlib import Path

from core.restart.state import RestartState
from core.restart import store


class RestartStoreTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "restart_state.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_save_and_load(self):
        s = RestartState(active_file_rel="a.py", cursor_index="3.2")
        saved = store.save(s, self.path)
        self.assertEqual(saved, self.path)
        self.assertTrue(self.path.is_file())
        loaded = store.load(self.path)
        self.assertEqual(loaded, s)

    def test_load_missing_file(self):
        self.assertIsNone(store.load(self.path))

    def test_load_broken_json(self):
        self.path.write_bytes(b"{not json")
        self.assertIsNone(store.load(self.path))

    def test_load_bom_stripped(self):
        s = RestartState(active_file_rel="a.py")
        import json
        payload = json.dumps(s.to_dict(), ensure_ascii=False).encode("utf-8")
        self.path.write_bytes(b"\xef\xbb\xbf" + payload)
        loaded = store.load(self.path)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.active_file_rel, "a.py")

    def test_consume_deletes_file(self):
        s = RestartState(active_file_rel="a.py")
        store.save(s, self.path)
        self.assertTrue(self.path.is_file())
        loaded = store.consume(self.path)
        self.assertEqual(loaded, s)
        self.assertFalse(self.path.is_file())

    def test_consume_removes_broken_file(self):
        self.path.write_bytes(b"garbage")
        self.assertIsNone(store.consume(self.path))
        self.assertFalse(self.path.is_file())

    def test_no_temp_files_after_save(self):
        s = RestartState()
        store.save(s, self.path)
        leftovers = list(self.dir.glob(".restart_state.*"))
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()