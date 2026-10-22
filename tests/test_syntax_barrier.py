"""Тесты барьера синтаксиса для набора файлов архивации (unittest)."""

import tempfile
import unittest
from pathlib import Path

from core.files import ChangedFile
from core.syntax.barrier import check_changed_files


def _cf(rel: str, status: str = 'M') -> ChangedFile:
    return ChangedFile(status=status, rel_path=rel)


class SyntaxBarrierTest(unittest.TestCase):
    """Барьер «всё или ничего» по набору файлов."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, rel: str, data: bytes) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def test_empty_files_ok(self):
        result = check_changed_files([], self.root)
        self.assertTrue(result.ok)
        self.assertEqual(result.issues, [])
        self.assertEqual(result.skipped, [])

    def test_valid_py_ok(self):
        self._write('a.py', b'x = 1\n')
        result = check_changed_files([_cf('a.py')], self.root)
        self.assertTrue(result.ok)
        self.assertEqual(result.issues, [])

    def test_broken_py_blocks(self):
        self._write('tests/_bad.py', b'def f(:\n    return 1\n')
        result = check_changed_files([_cf('tests/_bad.py', '??')], self.root)
        self.assertFalse(result.ok)
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issues[0].rel_path, 'tests/_bad.py')
        # Сообщение содержит номер строки (формат 'file:line: msg')
        self.assertRegex(result.issues[0].message, r':\d+:')

    def test_bom_stripped(self):
        self._write('bom.py', b'\xef\xbb\xbfx = 1\n')
        result = check_changed_files([_cf('bom.py')], self.root)
        self.assertTrue(result.ok, result.issues)

    def test_null_bytes_blocks(self):
        self._write('n.py', b'x = 1\n\x00\n')
        result = check_changed_files([_cf('n.py')], self.root)
        self.assertFalse(result.ok)
        self.assertIn('нулев', result.issues[0].message.lower())

    def test_bad_encoding_blocks(self):
        # Невалидный UTF-8 без нулевых байт (FF недопустим в UTF-8)
        self._write('enc.py', b'\xff\xfe\xff\xfe')
        result = check_changed_files([_cf('enc.py')], self.root)
        self.assertFalse(result.ok)
        self.assertIn('кодиров', result.issues[0].message.lower())

    def test_vault_skipped(self):
        self._write('vault/x.py', b'def f(:\n')
        result = check_changed_files([_cf('vault/x.py', 'V')], self.root)
        self.assertTrue(result.ok)
        self.assertIn('vault/x.py', result.skipped)

    def test_deleted_skipped(self):
        result = check_changed_files([_cf('gone.py', 'D')], self.root)
        self.assertTrue(result.ok)
        self.assertIn('gone.py', result.skipped)

    def test_md_skipped(self):
        self._write('readme.md', b'# ok\n')
        result = check_changed_files([_cf('readme.md')], self.root)
        self.assertTrue(result.ok)
        self.assertIn('readme.md', result.skipped)

    def test_broken_json_blocks(self):
        self._write('x.json', b'{"a": 1,}\n')
        result = check_changed_files([_cf('x.json')], self.root)
        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].rel_path, 'x.json')

    def test_valid_json_ok(self):
        self._write('ok.json', b'{"a": 1}\n')
        result = check_changed_files([_cf('ok.json')], self.root)
        self.assertTrue(result.ok)

    def test_mixed_valid_and_broken_blocks(self):
        self._write('good.py', b'x = 1\n')
        self._write('bad.py', b'def f(:\n')
        result = check_changed_files(
            [_cf('good.py'), _cf('bad.py')], self.root
        )
        self.assertFalse(result.ok)
        self.assertEqual([i.rel_path for i in result.issues], ['bad.py'])

    def test_missing_file_blocks(self):
        result = check_changed_files([_cf('nope.py', 'M')], self.root)
        self.assertFalse(result.ok)
        self.assertIn('отсутствует', result.issues[0].message.lower())


if __name__ == '__main__':
    unittest.main()