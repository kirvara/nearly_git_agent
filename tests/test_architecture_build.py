"""Тест свежести канона: ARCHITECTURE.md совпадает со сборкой из arch/."""

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

_SPEC = importlib.util.spec_from_file_location(
    "build_architecture", ROOT / "tools" / "build_architecture.py"
)
_BUILD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_BUILD)


class TestArchitectureBuild(unittest.TestCase):
    """Проверки сборки канона по частям."""

    def test_canon_is_fresh(self):
        """Канон совпадает со свежей сборкой из частей."""
        canon = _BUILD.read_canon()
        self.assertEqual(
            _BUILD.build_text(canon),
            canon,
            "Канон не свеж: запусти python tools/build_architecture.py",
        )

    def test_parts_exist(self):
        """Каждая часть из маркеров канона существует на диске."""
        for rel in _BUILD.marker_paths(_BUILD.read_canon()):
            self.assertTrue(
                (_BUILD.ROOT / rel).is_file(),
                f"нет файла части: {rel}",
            )


if __name__ == "__main__":
    unittest.main()
