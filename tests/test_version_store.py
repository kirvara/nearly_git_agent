# -*- coding: utf-8 -*-
"""Тесты core.version_store — хранилище .nga_versions.json."""

import json
import os
import tempfile
import unittest

from core.version_store import (
    DEFAULT_FILE_VERSION,
    DEFAULT_PROGRAM_VERSION,
    get_file_version,
    get_program_version,
    get_versions_path,
    load_versions,
    save_versions,
    set_file_version,
    set_program_version,
)


class TestVersionStore(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_versions_')
        self.path = os.path.join(self.tmp, '.nga_versions.json')

    def tearDown(self):
        for name in os.listdir(self.tmp):
            os.remove(os.path.join(self.tmp, name))
        os.rmdir(self.tmp)

    # -- load ----------------------------------------------------------

    def test_load_missing_returns_defaults(self):
        data = load_versions(self.path)
        self.assertEqual(data['program_version'], DEFAULT_PROGRAM_VERSION)
        self.assertEqual(data['files'], {})

    def test_load_broken_json_returns_defaults(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('{not json')
        data = load_versions(self.path)
        self.assertEqual(data['program_version'], DEFAULT_PROGRAM_VERSION)
        self.assertEqual(data['files'], {})

    def test_load_non_object_returns_defaults(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('[1, 2, 3]')
        data = load_versions(self.path)
        self.assertEqual(data['files'], {})

    def test_load_valid(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({
                'program_version': '1.2.3',
                'files': {'a.py': '0.0.5'},
            }, f)
        data = load_versions(self.path)
        self.assertEqual(data['program_version'], '1.2.3')
        self.assertEqual(data['files']['a.py'], '0.0.5')

    # -- save ----------------------------------------------------------

    def test_save_and_reload(self):
        data = {'program_version': '2.0.0', 'files': {'x.md': '1.0.1'}}
        self.assertTrue(save_versions(data, self.path))
        loaded = load_versions(self.path)
        self.assertEqual(loaded['program_version'], '2.0.0')
        self.assertEqual(loaded['files']['x.md'], '1.0.1')

    def test_save_creates_valid_json_utf8(self):
        data = {'program_version': '1.0.0', 'files': {'файл.py': '0.0.1'}}
        save_versions(data, self.path)
        with open(self.path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        self.assertEqual(raw['files']['файл.py'], '0.0.1')

    # -- file version --------------------------------------------------

    def test_get_file_version_default(self):
        data = {'files': {}}
        self.assertEqual(get_file_version(data, 'nope.py'), DEFAULT_FILE_VERSION)

    def test_get_file_version_existing(self):
        data = {'files': {'a.py': '1.0.2'}}
        self.assertEqual(get_file_version(data, 'a.py'), '1.0.2')

    def test_set_file_version(self):
        data = {'files': {}}
        set_file_version(data, 'a.py', '0.0.1')
        self.assertEqual(data['files']['a.py'], '0.0.1')

    def test_set_file_version_creates_files_dict(self):
        data = {}
        set_file_version(data, 'a.py', '0.0.1')
        self.assertEqual(data['files']['a.py'], '0.0.1')

    # -- program version -----------------------------------------------

    def test_get_program_version_default(self):
        self.assertEqual(get_program_version({}), DEFAULT_PROGRAM_VERSION)

    def test_set_program_version(self):
        data = {}
        set_program_version(data, '3.1.4')
        self.assertEqual(data['program_version'], '3.1.4')

    # -- path ----------------------------------------------------------

    def test_get_versions_path_custom_root(self):
        p = get_versions_path(self.tmp)
        self.assertTrue(p.endswith('.nga_versions.json'))
        self.assertIn(self.tmp, p)


if __name__ == '__main__':
    unittest.main()