# -*- coding: utf-8 -*-
"""Тесты для модуля core.settings."""

import unittest
import os
import sys
import json
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.settings import (
    DEFAULT_SETTINGS,
    get_settings_path,
    load_settings,
    save_settings,
    ensure_settings_file,
)


class TestSettings(unittest.TestCase):
    """Тесты модуля настроек."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_settings_')
        self.path = os.path.join(self.tmp, 'settings.json')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- get_settings_path ----

    def test_get_settings_path_default(self):
        """По умолчанию путь ведёт к корню проекта."""
        path = get_settings_path()
        self.assertTrue(path.endswith('settings.json'))
        self.assertIn('nearly_git_agent', path)

    def test_get_settings_path_custom(self):
        """С root=... путь указывает в указанную папку."""
        path = get_settings_path(root=self.tmp)
        self.assertEqual(path, self.path)

    # ---- load_settings ----

    def test_load_missing_file(self):
        """Нет файла — возвращаются умолчания."""
        data = load_settings(self.path)
        self.assertEqual(data['confirm_before_commit'], False)
        self.assertEqual(data['notify_statusbar'], True)
        self.assertEqual(data['notify_messagebox'], True)

    def test_load_broken_json(self):
        """Битый JSON — возвращаются умолчания."""
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('{broken')
        data = load_settings(self.path)
        self.assertEqual(data['confirm_before_commit'], False)

    def test_load_partial_file(self):
        """Файл без части ключей — недостающие берутся из умолчаний."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)
        data = load_settings(self.path)
        self.assertEqual(data['confirm_before_commit'], True)
        self.assertEqual(data['notify_statusbar'], True)  # из умолчаний

    def test_load_keeps_extra_keys(self):
        """Лишние ключи сохраняются."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'my_future_setting': 'value'}, f)
        data = load_settings(self.path)
        self.assertEqual(data.get('my_future_setting'), 'value')

    def test_load_json_not_dict(self):
        """JSON — не объект (например, список) → умолчания."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump([1, 2, 3], f)
        data = load_settings(self.path)
        self.assertEqual(data, DEFAULT_SETTINGS)

    # ---- save_settings ----

    def test_save_creates_file(self):
        """save_settings создаёт файл."""
        data = dict(DEFAULT_SETTINGS)
        result = save_settings(data, self.path)
        self.assertTrue(result)
        self.assertTrue(os.path.exists(self.path))

    def test_save_load_roundtrip(self):
        """Сохранение и загрузка сохраняют данные."""
        data = dict(DEFAULT_SETTINGS)
        data['confirm_before_commit'] = True
        save_settings(data, self.path)

        loaded = load_settings(self.path)
        self.assertEqual(loaded['confirm_before_commit'], True)

    # ---- ensure_settings_file ----

    def test_ensure_creates_missing(self):
        """ensure_settings_file создаёт файл, если его нет."""
        data, restored = ensure_settings_file(self.path)
        self.assertTrue(restored)
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(data['confirm_before_commit'], False)

    def test_ensure_ok_file(self):
        """ensure_settings_file не помечает как восстановленный, если файл валиден."""
        save_settings(dict(DEFAULT_SETTINGS), self.path)
        data, restored = ensure_settings_file(self.path)
        self.assertFalse(restored)

    def test_ensure_broken_file_restores(self):
        """Битый файл — пересоздаётся, restored=True."""
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('{broken json')
        data, restored = ensure_settings_file(self.path)
        self.assertTrue(restored)
        self.assertEqual(data, DEFAULT_SETTINGS)

        # Файл перезаписан валидным JSON
        with open(self.path, 'r', encoding='utf-8') as f:
            saved = json.load(f)
        self.assertEqual(saved, DEFAULT_SETTINGS)

    def test_ensure_partial_file_not_restored(self):
        """Файл с частью ключей — не помечается как восстановленный, но дополняется."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)
        data, restored = ensure_settings_file(self.path)
        self.assertFalse(restored)
        self.assertEqual(data['confirm_before_commit'], True)
        self.assertEqual(data['notify_statusbar'], True)

    def test_ensure_json_not_dict_restores(self):
        """JSON — не объект → восстановление."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump([1, 2, 3], f)
        data, restored = ensure_settings_file(self.path)
        self.assertTrue(restored)


if __name__ == '__main__':
    unittest.main()