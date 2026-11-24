"""Тесты каскадного поиска и панели результатов."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.search_cascade import search_project, _is_text_file


class TestSearchProject(unittest.TestCase):
    """Поиск по проекту: поиск вхождений, фильтры, пропуск файлов."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def _write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    def test_finds_matches_case_insensitive(self):
        self._write('a.py', 'Hello World\nsecond line\n')
        self._write('b.md', 'hello again\n')
        matches = search_project('hello', self.root)
        self.assertEqual(len(matches), 2)
        paths = {m['path'] for m in matches}
        self.assertEqual(
            paths, {os.path.join(self.root, 'a.py'),
                    os.path.join(self.root, 'b.md')})

    def test_match_fields(self):
        path = self._write('a.txt', 'first\nneedle here\nlast\n')
        matches = search_project('needle', self.root)
        self.assertEqual(len(matches), 1)
        m = matches[0]
        self.assertEqual(m['path'], path)
        self.assertEqual(m['line'], 2)
        self.assertEqual(m['text'], 'needle here')

    def test_skip_dirs(self):
        self._write('venv/lib.py', 'secret\n')
        self._write('__pycache__/c.py', 'secret\n')
        self._write('ok.py', 'secret\n')
        matches = search_project('secret', self.root)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['path'], os.path.join(self.root, 'ok.py'))

    def test_skip_files(self):
        self._write('trainer.db', 'should not be searched')
        matches = search_project('should', self.root)
        self.assertEqual(matches, [])

    def test_non_text_files_ignored(self):
        self._write('image.png', 'needle')
        self._write('archive.exe', 'needle')
        matches = search_project('needle', self.root)
        self.assertEqual(matches, [])

    def test_skip_path(self):
        path = self._write('a.py', 'needle\n')
        self._write('b.py', 'needle\n')
        matches = search_project('needle', self.root, skip_path=path)
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['path'], os.path.join(self.root, 'b.py'))

    def test_big_file_skipped(self):
        big = 'needle\n' * 300_000  # > 1_000_000 байт
        self._write('big.py', big)
        matches = search_project('needle', self.root)
        self.assertEqual(matches, [])

    def test_unreadable_file_skipped(self):
        self._write('a.py', 'needle\n')
        with mock.patch('builtins.open', side_effect=OSError('denied')):
            matches = search_project('needle', self.root)
        self.assertEqual(matches, [])

    def test_empty_query_no_crash(self):
        self._write('a.py', 'some text\n')
        matches = search_project('', self.root)
        self.assertEqual(len(matches), 1)

    def test_is_text_file(self):
        self.assertTrue(_is_text_file('script.py'))
        self.assertTrue(_is_text_file('README.md'))
        self.assertFalse(_is_text_file('photo.jpg'))
        self.assertFalse(_is_text_file('lib.dll'))


if __name__ == '__main__':
    unittest.main()
