# -*- coding: utf-8 -*-
"""Тесты core.version_service — оркестратор версионирования.

Моки git_ops (head/commit_files/show_file), временный каталог
для файлов на диске и .nga_versions.json.
"""

import os
import tempfile
import unittest
from unittest.mock import patch

from core.version_service import (
    update_versions_after_commit,
    _read_worktree_file,
)
from core import version_store


def _ok(stdout=''):
    return {'success': True, 'stdout': stdout, 'stderr': '', 'returncode': 0}


def _fail(stderr='error'):
    return {'success': False, 'stdout': '', 'stderr': stderr, 'returncode': 1}


def _show_ok(content):
    return {
        'success': True, 'stdout': content or '',
        'stderr': '', 'returncode': 0, 'content': content,
    }


class TestReadWorktreeFile(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_vs_')

    def tearDown(self):
        for name in os.listdir(self.tmp):
            p = os.path.join(self.tmp, name)
            if os.path.isfile(p):
                os.remove(p)
        os.rmdir(self.tmp)

    def test_reads_existing(self):
        p = os.path.join(self.tmp, 'a.py')
        with open(p, 'w', encoding='utf-8') as f:
            f.write('print(1)\n')
        self.assertEqual(_read_worktree_file(self.tmp, 'a.py'), 'print(1)\n')

    def test_missing_returns_none(self):
        self.assertIsNone(_read_worktree_file(self.tmp, 'nope.py'))


class TestUpdateVersionsAfterCommit(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_vs_')
        self.versions_path = os.path.join(self.tmp, '.nga_versions.json')

    def tearDown(self):
        for name in os.listdir(self.tmp):
            p = os.path.join(self.tmp, name)
            if os.path.isfile(p):
                os.remove(p)
        os.rmdir(self.tmp)

    def _write_file(self, rel, content):
        p = os.path.join(self.tmp, rel)
        parent = os.path.dirname(p)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(content)

    def _load(self):
        return version_store.load_versions(self.versions_path)

    # -- head ----------------------------------------------------------

    def test_no_head_returns_empty(self):
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value=None):
            result = update_versions_after_commit(self.tmp)
        self.assertEqual(result['updated'], {})
        self.assertEqual(result['skipped'], [])
        self.assertFalse(result['saved'])
        self.assertEqual(result['total_count'], 0)
        self.assertIsNone(result['program_version'])
    
    # -- новый файл ----------------------------------------------------

    def test_new_file_gets_0_0_1(self):
        self._write_file('a.py', 'print(1)\n')
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(None)), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertEqual(result['updated'], {'a.py': '0.0.1'})
        self.assertTrue(result['saved'])
        self.assertEqual(
            version_store.get_file_version(self._load(), 'a.py'), '0.0.1'
        )

    # -- изменённый: малый объём -> Z ---------------------------------

    def test_modified_small_change_raises_z(self):
        old = '\n'.join(f'line {i}' for i in range(100))
        new_lines = old.splitlines()
        new_lines[0] = 'CHANGED'
        new = '\n'.join(new_lines)
        self._write_file('a.py', new)
        # начальная версия 1.2.3
        version_store.save_versions(
            {'program_version': '0.0.0', 'files': {'a.py': '1.2.3'}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(old)), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertEqual(result['updated']['a.py'], '1.2.4')

    # -- изменённый: >= 25% -> Y ---------------------------------------

    def test_modified_y_threshold(self):
        old = '\n'.join(f'line {i}' for i in range(100))
        new_lines = old.splitlines()
        for i in range(30):
            new_lines[i] = f'CHANGED {i}'
        new = '\n'.join(new_lines)
        self._write_file('a.py', new)
        version_store.save_versions(
            {'program_version': '0.0.0', 'files': {'a.py': '1.2.3'}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(old)), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertTrue(result['updated']['a.py'].startswith('1.3.'))

    # -- изменённый: >= 75% -> X ---------------------------------------

    def test_modified_x_threshold(self):
        old = '\n'.join(f'line {i}' for i in range(100))
        new_lines = old.splitlines()
        for i in range(80):
            new_lines[i] = f'CHANGED {i}'
        new = '\n'.join(new_lines)
        self._write_file('a.py', new)
        version_store.save_versions(
            {'program_version': '0.0.0', 'files': {'a.py': '1.2.3'}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(old)), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertEqual(result['updated']['a.py'], '2.0.0')

    # -- удалённый -----------------------------------------------------

    def test_deleted_file_skipped(self):
        # файла a.py на диске нет; коммит его удалил
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok('old content')), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertEqual(result['updated'], {})
        self.assertEqual(result['skipped'], ['a.py'])

    # -- пустой коммит -------------------------------------------------

    def test_empty_commit_no_changes(self):
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=[]), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertEqual(result['updated'], {})
        self.assertEqual(result['skipped'], [])
        self.assertFalse(result['saved'])

    # -- глобальная версия программы -----------------------------------

    def test_program_version_updated_by_fraction(self):
        # 1 файл из 10 трекаемых -> 10% -> Z+1.
        self._write_file('a.py', 'print(1)\n')
        version_store.save_versions(
            {'program_version': '1.2.3', 'files': {}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(None)), \
             patch('core.version_service.git_ops.git_ls_files',
                   return_value=[f'f{i}.py' for i in range(10)]), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertTrue(result['saved'])
        self.assertEqual(
            version_store.get_program_version(self._load()), '1.2.4'
        )

    def test_program_version_big_fraction_raises_major(self):
        # 1 файл из 1 трекаемого -> 100% -> X+1.
        self._write_file('a.py', 'print(1)\n')
        version_store.save_versions(
            {'program_version': '1.2.3', 'files': {}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=['a.py']), \
             patch('core.version_service.git_ops.git_show_file',
                   return_value=_show_ok(None)), \
             patch('core.version_service.git_ops.git_ls_files',
                   return_value=['a.py']), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertTrue(result['saved'])
        self.assertEqual(
            version_store.get_program_version(self._load()), '2.0.0'
        )
    

    def test_program_version_not_changed_when_nothing_updated(self):
        # Нет файлов в коммите -> program_version не трогаем.
        version_store.save_versions(
            {'program_version': '1.2.3', 'files': {}},
            self.versions_path,
        )
        with patch('core.version_service.git_ops.git_head_hash',
                   return_value='abc123'), \
             patch('core.version_service.git_commit_files',
                   return_value=[]), \
             patch('core.version_store.get_versions_path',
                   return_value=self.versions_path):
            result = update_versions_after_commit(self.tmp)

        self.assertFalse(result['saved'])
        self.assertEqual(
            version_store.get_program_version(self._load()), '1.2.3'
        )


if __name__ == '__main__':
    unittest.main()