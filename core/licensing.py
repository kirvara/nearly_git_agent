 # -*- coding: utf-8 -*-
"""Модуль проверки лицензий (Free vs Pro).

Читает файл license.json из корня проекта.
Проверяет подпись с помощью публичного ключа (Ed25519).
Если подпись верна и срок не истек — возвращает True (Pro).
Иначе — False (Free).
"""

import json
import os
from datetime import datetime
from pathlib import Path

try:
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from cryptography.hazmat.primitives import serialization
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


PUBLIC_KEY_HEX = "f96a16f47e59e64ab02fda1d79048550b386fc2cd846e59ff6aa0ace3a1fa31e"


def get_license_path(project_root: str | os.PathLike) -> Path:
    """Путь к файлу лицензии."""
    return Path(project_root) / "license.json"


def is_pro(project_root: str | os.PathLike) -> bool:
    """Проверить, активирована ли Pro-версия.
    
    Возвращает True, если лицензия валидна.
    """
    if not CRYPTO_AVAILABLE:
        return False

    lic_path = get_license_path(project_root)
    if not lic_path.exists():
        return False

    try:
        with open(lic_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Проверка срока действия
        expires_str = data.get('expires')
        if expires_str:
            expires = datetime.strptime(expires_str, '%Y-%m-%d')
            if datetime.now() > expires:
                return False

        # Проверка подписи 
        signature = bytes.fromhex(data.get('signature', ''))
        payload = f"{data.get('user')}|{data.get('expires')}".encode('utf-8')
        pub_key = ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(PUBLIC_KEY_HEX))
        pub_key.verify(signature, payload)
        
        return True  # Если проверка прошла успешно

    except Exception:
        return False


def get_license_info(project_root: str | os.PathLike) -> dict | None:
    """Получить информацию о лицензии (если есть)."""
    lic_path = get_license_path(project_root)
    if not lic_path.exists():
        return None
    try:
        with open(lic_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None