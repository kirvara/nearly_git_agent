"""
Определение кодировки файлов для встроенного редактора.

Перенесено из files_tab.py (шаг 0.2).
"""

# Порядок попыток декодирования. Первая удачная — используется.
# utf-8-sig — тот же utf-8, но снимает BOM, если он есть.
ENCODING_ATTEMPTS = ('utf-8-sig', 'utf-16', 'utf-32', 'utf-8', 'cp1251')


def decode_bytes(raw: bytes):
    """Попробовать декодировать байты.

    Возвращает (text, encoding) или (None, None), если ничего не подошло.
    """
    for enc in ENCODING_ATTEMPTS:
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    return None, None