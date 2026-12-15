"""
Определение кодировки файлов для встроенного редактора.

decode_bytes: байты → (text, encoding) или (None, None).

Логика:
1. Если в начале файла BOM — определяем кодировку по BOM.
   utf-8 BOM (EF BB BF) — срезается: наружу чистый utf-8 без
   метки, кодировка 'utf-8' (без суффикса sig). BOM-кодировки
   utf-16 / utf-32 распознаются как раньше — там метка
   структурно обязательна и остаётся под управлением кодека.
2. Нет BOM — пробуем строгий utf-8.
3. Упал utf-8 — проверяем, не бинарник ли (наличие \x00
   в первых BINARY_CHECK_BYTES байтах).
4. Не бинарник — пробуем cp1251 (он принимает любые байты).

Перенесено из files_tab.py (шаг 0.2).
Переработано: BOM-first вместо перебора кодировок (шаг 0.5).
Патч BUG-003: utf-8 BOM отрезается, наружу чистый utf-8.
"""

# Сколько байт смотреть при проверке на бинарник.
BINARY_CHECK_BYTES = 4096


# BOM (Byte Order Mark) — метка порядка байт в начале файла.
# Порядок важен: utf-32-LE начинается с BOM utf-16-LE, поэтому
# utf-32 надо проверять раньше utf-16.
_BOMS = (
    (b'\xef\xbb\xbf',        'utf-8'),       # utf-8 с BOM: срезаем, отдаём utf-8
    (b'\xff\xfe\x00\x00',    'utf-32'),      # utf-32-LE
    (b'\x00\x00\xfe\xff',    'utf-32'),      # utf-32-BE
    (b'\xff\xfe',            'utf-16'),      # utf-16-LE
    (b'\xfe\xff',            'utf-16'),      # utf-16-BE
)


def decode_bytes(raw: bytes):
    """Определить кодировку и декодировать байты.

    Возвращает (text, encoding) или (None, None), если файл —
    бинарный или кодировка не распознана.

    utf-8 BOM отрезается: возвращается чистый текст и 'utf-8'.
    """
    # 1. BOM
    for bom, enc in _BOMS:
        if raw.startswith(bom):
            if bom == b'\xef\xbb\xbf':
                # utf-8 BOM: метка не нужна, срезаем и декодируем
                # остаток как обычный utf-8. Отдаём 'utf-8', не sig.
                body = raw[len(bom):]
                try:
                    return body.decode('utf-8'), 'utf-8'
                except UnicodeDecodeError:
                    # BOM есть, но данные битые — дальше не пробуем
                    return None, None
            try:
                return raw.decode(enc), enc
            except UnicodeDecodeError:
                # BOM есть, но данные битые — дальше не пробуем
                return None, None

    # 2. Нет BOM — строгий utf-8
    try:
        return raw.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        pass

    # 3. Проверка на бинарник: \x00 в первых N байтах
    if b'\x00' in raw[:BINARY_CHECK_BYTES]:
        return None, None

    # 4. Не бинарник — cp1251 (принимает любые байты)
    try:
        return raw.decode('cp1251'), 'cp1251'
    except UnicodeDecodeError:
        # Теоретически недостижимо, но на всякий случай
        return None, None