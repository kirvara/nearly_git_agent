"""Тесты барьера синтаксиса: файлы с BOM не дают ложных ошибок (BUG-003)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.files import ChangedFile
from core.syntax.barrier import check_changed_files


BOM_BYTES = b'\xef\xbb\xbf'


class TestBarrierBom(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_barrier_bom_')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, rel, data):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)

    def _check(self, rel):
        return check_changed_files(
            [ChangedFile(rel_path=rel, status='M')],
            self.tmp,
        )

    def test_py_with_bom_ok(self):
        """.py с BOM и валидным синтаксисом — issues пуст."""
        self._write('good.py', BOM_BYTES + 'x = 1\n'.encode('utf-8'))
        result = self._check('good.py')
        self.assertTrue(result.ok)
        self.assertEqual(result.issues, [])

    def test_py_with_bom_real_error_caught(self):
        """BOM не маскирует настоящую синтаксическую ошибку."""
        self._write('bad.py', BOM_BYTES + 'def (\n'.encode('utf-8'))
        result = self._check('bad.py')
        self.assertFalse(result.ok)
        self.assertTrue(result.issues)

    def test_json_with_bom_ok(self):
        """.json с BOM и валидной структурой — issues пуст."""
        self._write('ok.json', BOM_BYTES + '{"a": 1}\n'.encode('utf-8'))
        result = self._check('ok.json')
        self.assertTrue(result.ok)
        self.assertEqual(result.issues, [])


if __name__ == '__main__':
    unittest.main()