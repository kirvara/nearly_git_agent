# -*- coding: utf-8 -*-
"""Тесты для модуля core.licensing."""

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cryptography.hazmat.primitives.asymmetric import ed25519

from core import licensing


def _iso(days_from_now: int) -> str:
    """Дата в формате '%Y-%m-%d' относительно сегодня."""
    return (datetime.now() + timedelta(days=days_from_now)).strftime('%Y-%m-%d')


class _CryptoBase(unittest.TestCase):
    """Генерирует эфемерную пару Ed25519 и подменяет публичный ключ.

    Приватный ключ используется, чтобы подписывать payload'ы в тестах.
    """

    @classmethod
    def setUpClass(cls):
        cls._private = ed25519.Ed25519PrivateKey.generate()
        cls._public = cls._private.public_key()
        # Подменяем публичный ключ модуля на время тестов
        cls._pub_hex = cls._public.public_bytes_raw().hex()
        cls._patch = patch.object(licensing, 'PUBLIC_KEY_HEX', cls._pub_hex)
        cls._patch.start()

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()

    def _make_license(self, directory: str,
                      user: str = "testuser",
                      expires: str | None = None,
                      valid: bool = True,
                      corrupt_signature: bool = False) -> Path:
        """Записать license.json с корректной/битой подписью."""
        exp = expires if expires is not None else _iso(30)
        payload = f"{user}|{exp}".encode('utf-8')
        if valid:
            sig = self._private.sign(payload)
        else:
            # Подпись от другого ключа
            sig = ed25519.Ed25519PrivateKey.generate().sign(payload)
        if corrupt_signature:
            sig_hex = "deadbeef"  # неверная длина
        else:
            sig_hex = sig.hex()
        data = {"user": user, "expires": exp, "signature": sig_hex}
        path = Path(directory) / "license.json"
        path.write_text(json.dumps(data), encoding='utf-8')
        return path


class TestDevMode(unittest.TestCase):
    """is_dev_mode: переменная окружения и файл dev.mode."""

    def test_env_var_dev(self):
        with patch.dict(os.environ, {'NGA_DEV': '1'}):
            self.assertTrue(licensing.is_dev_mode())

    def test_env_var_not_dev(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(licensing, 'get_nga_root',
                              return_value=Path(tempfile.gettempdir()) / 'nga_nonexistent_xyz'):
                self.assertFalse(licensing.is_dev_mode())

    def test_env_var_other_value(self):
        with patch.dict(os.environ, {'NGA_DEV': '0'}):
            with patch.object(licensing, 'get_nga_root',
                              return_value=Path(tempfile.gettempdir()) / 'nga_nonexistent_xyz'):
                self.assertFalse(licensing.is_dev_mode())

    def test_dev_marker_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / 'dev.mode'
            marker.write_text('', encoding='utf-8')
            with patch.object(licensing, 'get_nga_root', return_value=Path(tmp)):
                with patch.dict(os.environ, {}, clear=True):
                    self.assertTrue(licensing.is_dev_mode())

    def test_no_dev_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(licensing, 'get_nga_root', return_value=Path(tmp)):
                with patch.dict(os.environ, {}, clear=True):
                    self.assertFalse(licensing.is_dev_mode())


class TestLicensePaths(unittest.TestCase):
    """get_license_path / get_nga_root."""

    def test_get_license_path(self):
        p = licensing.get_license_path('/tmp/project')
        self.assertEqual(Path(p), Path('/tmp/project/license.json'))

    def test_get_license_path_pathlike(self):
        p = licensing.get_license_path(Path('/tmp/project'))
        self.assertEqual(Path(p), Path('/tmp/project/license.json'))

    def test_get_nga_root_is_parent_of_core(self):
        root = licensing.get_nga_root()
        self.assertEqual(root.name, Path(licensing.__file__).resolve().parent.parent.name)


class TestLicenseFile(_CryptoBase):
    """_check_license_file: реальная верификация Ed25519."""

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(licensing._check_license_file(Path(tmp) / 'license.json'))

    def test_valid_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, expires=_iso(30))
            self.assertTrue(licensing._check_license_file(path))

    def test_expired_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, expires=_iso(-1))
            self.assertFalse(licensing._check_license_file(path))

    def test_expires_today_is_valid(self):
        """Сегодня <= expires → валидно (проверка `>`)."""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, expires=_iso(0))
            self.assertTrue(licensing._check_license_file(path))

    def test_wrong_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, valid=False)
            self.assertFalse(licensing._check_license_file(path))

    def test_corrupt_signature_hex(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, corrupt_signature=True)
            self.assertFalse(licensing._check_license_file(path))

    def test_tampered_payload(self):
        """Подпись валидна для (user, expires), но user в файле изменён."""
        with tempfile.TemporaryDirectory() as tmp:
            path = self._make_license(tmp, user="alice", expires=_iso(30))
            raw = json.loads(path.read_text(encoding='utf-8'))
            raw['user'] = "bob"  # подпись теперь не сходится
            path.write_text(json.dumps(raw), encoding='utf-8')
            self.assertFalse(licensing._check_license_file(path))

    def test_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'license.json'
            path.write_text('{not json', encoding='utf-8')
            self.assertFalse(licensing._check_license_file(path))

    def test_no_signature_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'license.json'
            path.write_text(json.dumps({"user": "u", "expires": _iso(30)}), encoding='utf-8')
            self.assertFalse(licensing._check_license_file(path))

    def test_no_expires_field_still_checks_signature(self):
        """Нет поля expires — срок не проверяется, решает подпись."""
        with tempfile.TemporaryDirectory() as tmp:
            user = "testuser"
            payload = f"{user}|None".encode('utf-8')
            sig = self._private.sign(payload).hex()
            path = Path(tmp) / 'license.json'
            path.write_text(json.dumps({"user": user, "signature": sig}),
                            encoding='utf-8')
            self.assertTrue(licensing._check_license_file(path))


class TestIsPro(_CryptoBase):
    """is_pro: порядок проверок и комбинации источников."""

    def test_dev_mode_returns_true(self):
        with patch.object(licensing, 'is_dev_mode', return_value=True):
            self.assertTrue(licensing.is_pro('/tmp/whatever'))

    def test_no_crypto_returns_false(self):
        with patch.object(licensing, 'is_dev_mode', return_value=False), \
             patch.object(licensing, 'CRYPTO_AVAILABLE', False):
            self.assertFalse(licensing.is_pro('/tmp/whatever'))

    def test_project_license_valid(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            self._make_license(proj, expires=_iso(30))
            with patch.object(licensing, 'is_dev_mode', return_value=False), \
                 patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertTrue(licensing.is_pro(proj))

    def test_global_license_valid(self):
        """Проектной лицензии нет — используется глобальная из NGA."""
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            self._make_license(nga, expires=_iso(30))
            with patch.object(licensing, 'is_dev_mode', return_value=False), \
                 patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertTrue(licensing.is_pro(proj))

    def test_project_overrides_global(self):
        """Проектная истекла — глобальная валидна → True (проверка порядка)."""
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            self._make_license(proj, expires=_iso(-1))  # истёкшая
            self._make_license(nga, expires=_iso(30))   # валидная
            with patch.object(licensing, 'is_dev_mode', return_value=False), \
                 patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertTrue(licensing.is_pro(proj))

    def test_no_license_anywhere(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            with patch.object(licensing, 'is_dev_mode', return_value=False), \
                 patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertFalse(licensing.is_pro(proj))

    def test_both_invalid(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            self._make_license(proj, valid=False)
            self._make_license(nga, valid=False)
            with patch.object(licensing, 'is_dev_mode', return_value=False), \
                 patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertFalse(licensing.is_pro(proj))


class TestGetLicenseInfo(unittest.TestCase):
    """get_license_info: чтение, приоритет, ошибки."""

    def test_project_license_preferred(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            (Path(proj) / 'license.json').write_text(
                json.dumps({"user": "proj", "expires": "2099-01-01"}), encoding='utf-8')
            (Path(nga) / 'license.json').write_text(
                json.dumps({"user": "global", "expires": "2099-01-01"}), encoding='utf-8')
            with patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                info = licensing.get_license_info(proj)
            self.assertEqual(info['user'], 'proj')

    def test_fallback_to_global(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            (Path(nga) / 'license.json').write_text(
                json.dumps({"user": "global"}), encoding='utf-8')
            with patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                info = licensing.get_license_info(proj)
            self.assertEqual(info['user'], 'global')

    def test_none_when_absent(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            with patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertIsNone(licensing.get_license_info(proj))

    def test_malformed_project_falls_back_to_global(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            (Path(proj) / 'license.json').write_text('{bad', encoding='utf-8')
            (Path(nga) / 'license.json').write_text(
                json.dumps({"user": "global"}), encoding='utf-8')
            with patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                info = licensing.get_license_info(proj)
            self.assertEqual(info['user'], 'global')

    def test_malformed_both_returns_none(self):
        with tempfile.TemporaryDirectory() as proj, \
             tempfile.TemporaryDirectory() as nga:
            (Path(proj) / 'license.json').write_text('{bad', encoding='utf-8')
            (Path(nga) / 'license.json').write_text('{bad', encoding='utf-8')
            with patch.object(licensing, 'get_nga_root', return_value=Path(nga)):
                self.assertIsNone(licensing.get_license_info(proj))


if __name__ == '__main__':
    unittest.main()