 # -*- coding: utf-8 -*-
"""Генератор лицензий для NearlyGitAgent (запускается только автором).

Использование:
    python tools/keygen.py --user "Иван" --expires 2027-12-31

Создает:
1. Приватный ключ (если его нет): tools/private_key.pem
2. Публичный ключ (выводит в консоль, его нужно вставить в core/licensing.py)
3. Файл license.json (отдается пользователю)
"""

import sys
import json
import argparse
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization


TOOLS_DIR = Path(__file__).parent
PRIVATE_KEY_PATH = TOOLS_DIR / "private_key.pem"
PUBLIC_KEY_PATH = TOOLS_DIR / "public_key.pem"


def generate_keys():
    """Сгенерировать пару ключей, если их нет."""
    if PRIVATE_KEY_PATH.exists() and PUBLIC_KEY_PATH.exists():
        print("Ключи уже существуют. Использую их.")
        return

    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

        # Сохраняем приватный ключ (НИКОМУ НЕ ПОКАЗЫВАТЬ)
    with open(PRIVATE_KEY_PATH, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        ))
    
    # Сохраняем публичный ключ (его вставляем в licensing.py)
    with open(PUBLIC_KEY_PATH, "wb") as f:
        f.write(public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ))
    
    print(f"Ключи созданы: {PRIVATE_KEY_PATH} и {PUBLIC_KEY_PATH}")


def create_license(user_name: str, expires: str):
    """Создать файл лицензии для пользователя."""
    if not PRIVATE_KEY_PATH.exists():
        print("Ошибка: Приватный ключ не найден. Сначала запустите генерацию ключей.")
        return

        # Загружаем приватный ключ
    with open(PRIVATE_KEY_PATH, "rb") as f:
        raw_bytes = f.read()
        # Если файл в формате PEM (старый), извлекаем сырые байты
        if b"-----BEGIN" in raw_bytes:
            private_key = serialization.load_pem_private_key(raw_bytes, password=None)
        else:
            private_key = ed25519.Ed25519PrivateKey.from_private_bytes(raw_bytes)

    # Формируем данные
    payload = f"{user_name}|{expires}".encode("utf-8")
    signature = private_key.sign(payload).hex()

    license_data = {
        "user": user_name,
        "expires": expires,
        "signature": signature
    }

    # Сохраняем в корень проекта
    lic_path = Path(__file__).parent.parent / "license.json"
    with open(lic_path, "w", encoding="utf-8") as f:
        json.dump(license_data, f, indent=2, ensure_ascii=False)

    print(f"Лицензия создана: {lic_path}")
    print(f"Пользователь: {user_name}")
    print(f"Действует до: {expires}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Генератор лицензий")
    parser.add_argument("--user", required=True, help="Имя пользователя")
    parser.add_argument("--expires", required=True, help="Дата окончания (ГГГГ-ММ-ДД)")
    args = parser.parse_args()

    generate_keys()
    create_license(args.user, args.expires)