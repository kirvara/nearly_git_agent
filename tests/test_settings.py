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
    SERVICE_KEYS,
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

    # ---- новые ключи: архив ----

    def test_default_has_archive_keys(self):
        """В DEFAULT_SETTINGS есть все ключи архива."""
        for key in (
            'archive_enabled',
            'archive_interval_minutes',
            'archive_on_close',
            'archive_on_close_ask',
            'archive_format',
            'archive_include_ignored',
            'archive_prune_enabled',
            'archive_prune_keep',
        ):
            self.assertIn(key, DEFAULT_SETTINGS)

    def test_default_archive_values(self):
        """Значения архива по умолчанию — ожидаемые."""
        self.assertEqual(DEFAULT_SETTINGS['archive_enabled'], True)
        self.assertEqual(DEFAULT_SETTINGS['archive_interval_minutes'], 60)
        self.assertEqual(DEFAULT_SETTINGS['archive_on_close'], True)
        self.assertEqual(DEFAULT_SETTINGS['archive_on_close_ask'], True)
        self.assertEqual(DEFAULT_SETTINGS['archive_format'], 'zip')

    # ---- новые ключи: облако ----

    def test_default_has_cloud_keys(self):
        """В DEFAULT_SETTINGS есть ключи облака."""
        self.assertIn('cloud_enabled', DEFAULT_SETTINGS)
        self.assertIn('cloud_dir', DEFAULT_SETTINGS)

    def test_default_cloud_values(self):
        """Значения ключей облака по умолчанию."""
        self.assertEqual(DEFAULT_SETTINGS['cloud_enabled'], False)
        self.assertEqual(
            DEFAULT_SETTINGS['cloud_dir'],
            r'C:\Users\W\Yandex.Disk',
        )

    # ---- новые ключи: журнал ----

    def test_default_has_journal_key(self):
        """В DEFAULT_SETTINGS есть ключ journal_max_entries."""
        self.assertIn('journal_max_entries', DEFAULT_SETTINGS)

    def test_default_journal_value(self):
        """journal_max_entries по умолчанию — 20."""
        self.assertEqual(DEFAULT_SETTINGS['journal_max_entries'], 20)

    # ---- новые ключи: файлы ----

    def test_default_has_files_keys(self):
        """В DEFAULT_SETTINGS есть ключи вкладки «Файлы»."""
        self.assertIn('files_show_hidden', DEFAULT_SETTINGS)
        self.assertIn('files_expand_level', DEFAULT_SETTINGS)

    def test_default_files_values(self):
        """Значения ключей «Файлы» по умолчанию."""
        self.assertEqual(DEFAULT_SETTINGS['files_show_hidden'], False)
        self.assertEqual(DEFAULT_SETTINGS['files_expand_level'], 1)

    # ---- служебные ключи ----

    def test_last_archive_time_default_zero(self):
        """last_archive_time по умолчанию — 0."""
        self.assertEqual(DEFAULT_SETTINGS['last_archive_time'], 0)

    def test_service_keys_contains_last_archive_time(self):
        """last_archive_time в SERVICE_KEYS."""
        self.assertIn('last_archive_time', SERVICE_KEYS)

    def test_service_keys_not_contains_cloud_keys(self):
        """Ключи облака — пользовательские, не служебные."""
        self.assertNotIn('cloud_enabled', SERVICE_KEYS)
        self.assertNotIn('cloud_dir', SERVICE_KEYS)

    def test_service_keys_not_contains_journal_key(self):
        """journal_max_entries — пользовательский, не служебный."""
        self.assertNotIn('journal_max_entries', SERVICE_KEYS)

    # ---- миграция: файл без новых ключей ----

    def test_load_old_file_gets_new_keys(self):
        """Старый settings.json без новых ключей — дополняется умолчаниями."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)

        data = load_settings(self.path)
        self.assertEqual(data['confirm_before_commit'], True)   # старое
        self.assertEqual(data['archive_enabled'], True)         # новое
        self.assertEqual(data['files_expand_level'], 1)         # новое
        self.assertEqual(data['last_archive_time'], 0)          # служебное

    def test_load_old_file_gets_cloud_keys(self):
        """Старый файл без облачных ключей — дополняется."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)

        data = load_settings(self.path)
        self.assertEqual(data['cloud_enabled'], False)
        self.assertEqual(data['cloud_dir'], r'C:\Users\W\Yandex.Disk')

    def test_load_old_file_gets_journal_key(self):
        """Старый файл без journal_max_entries — дополняется."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)

        data = load_settings(self.path)
        self.assertEqual(data['journal_max_entries'], 20)

    def test_ensure_old_file_adds_new_keys(self):
        """ensure_settings_file дополняет старый файл новыми ключами."""
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'confirm_before_commit': True}, f)

        data, restored = ensure_settings_file(self.path)
        self.assertFalse(restored)                              # не восстановлен
        self.assertEqual(data['archive_enabled'], True)
        self.assertEqual(data['cloud_enabled'], False)
        self.assertEqual(data['journal_max_entries'], 20)

        # Файл на диске тоже дополнен
        with open(self.path, 'r', encoding='utf-8') as f:
            saved = json.load(f)
        self.assertIn('archive_enabled', saved)
        self.assertIn('cloud_enabled', saved)
        self.assertIn('journal_max_entries', saved)


if __name__ == '__main__':
    unittest.main()