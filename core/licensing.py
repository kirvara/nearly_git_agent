# -*- coding: utf-8 -*-
"""Модуль проверки лицензий (Free vs Pro) с поддержкой Dev-режима.

Проверяет лицензию в корне проекта и корне NGA.
Если включён Dev-режим (переменная окружения NGA_DEV=1 или файл dev.mode),
всегда возвращает True (Pro).
"""

import json
import os
from datetime import datetime
from pathlib import Path

try:
    from cryptography.hazmat.primitives.asymmetric import ed25519
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


PUBLIC_KEY_HEX = "f96a16f47e59e64ab02fda1d79048550b386fc2cd846e59ff6aa0ace3a1fa31e"


def get_license_path(project_root: str | os.PathLike) -> Path:
    """Путь к файлу лицензии в корне проекта."""
    return Path(project_root) / "license.json"


def get_nga_root() -> Path:
    """Путь к корню установки NGA (где лежит core/licensing.py)."""
    return Path(__file__).resolve().parent.parent


def is_dev_mode(project_root: str | os.PathLike | None = None) -> bool:
    """Проверить, включён ли режим разработчика.
    
    Включается:
    - переменной окружения NGA_DEV=1
    - файлом dev.mode в корне текущего проекта (если project_root передан)
    - файлом dev.mode в корне NGA (если project_root не передан)
    """
    if os.environ.get("NGA_DEV") == "1":
        return True
    
    # Ищем dev.mode в текущем проекте (если передан), иначе в корне NGA
    if project_root:
        dev_marker = Path(project_root) / "dev.mode"
    else:
        dev_marker = get_nga_root() / "dev.mode"
        
    if dev_marker.exists():
        return True
        
    return False


def is_pro(project_root: str | os.PathLike) -> bool:
    """Проверить, активирована ли Pro-версия.
    
    В Dev-режиме всегда возвращает True.
    Иначе проверяет лицензию (проекта -> глобальную).
    """
    # 1. Dev-режим — всегда Pro (ищем в текущем проекте)
    if is_dev_mode(project_root):
        return True

    # 2. Проверка криптографии
    if not CRYPTO_AVAILABLE:
        return False

    # 3. Проверяем лицензию в корне текущего проекта
    if _check_license_file(get_license_path(project_root)):
        return True

    # 4. Проверяем глобальную лицензию в корне NGA
    nga_license = get_nga_root() / "license.json"
    if _check_license_file(nga_license):
        return True

    return False


def _check_license_file(lic_path: Path) -> bool:
    """Проверить валидность конкретного файла лицензии."""
    if not lic_path.exists():
        return False

    try:
        with open(lic_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        expires_str = data.get('expires')
        if expires_str:
            # Лицензия действует до конца дня expires (23:59:59),
            # иначе она «сгорает» в 00:00:01 последнего дня.
            expires = datetime.strptime(expires_str, '%Y-%m-%d').replace(
                hour=23, minute=59, second=59, microsecond=999999
            )
            if datetime.now() > expires:
                return False

        signature = bytes.fromhex(data.get('signature', ''))
        payload = f"{data.get('user')}|{data.get('expires')}".encode('utf-8')
        pub_key = ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(PUBLIC_KEY_HEX))
        pub_key.verify(signature, payload)
        
        return True
    except Exception:
        return False


def get_license_info(project_root: str | os.PathLike) -> dict | None:
    """Получить информацию о лицензии."""
    lic_path = get_license_path(project_root)
    if lic_path.exists():
        try:
            with open(lic_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass

    nga_lic = get_nga_root() / "license.json"
    if nga_lic.exists():
        try:
            with open(nga_lic, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
            
    return None