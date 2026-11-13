# -*- coding: utf-8 -*-
"""РџРѕРґСЃРІРµС‚РєР° СЃРёРЅС‚Р°РєСЃРёСЃР° Python (regex, Р±РµР· Tkinter).

РњРѕРґСѓР»СЊ РІРѕР·РІСЂР°С‰Р°РµС‚ СЃРїРёСЃРѕРє (start, end, tag) РІ СЃРёРјРІРѕР»СЊРЅС‹С… РёРЅРґРµРєСЃР°С….
РСЃРїРѕР»СЊР·РѕРІР°РЅРёРµ:
    from ui.editor.highlight import highlight_python
    spans = highlight_python(text)  # [(start, end, 'keyword'), ...]
"""

import re
from typing import List, Tuple

# РџР°Р»РёС‚СЂР° (VS Code Dark)
COLORS = {
    'keyword': '#c670e0',
    'string': '#73c991',
    'comment': '#9fa8b3',
    'number': '#f7b45e',
    'decorator': '#c8c8c8',
    'function': '#c8c8c8',
    'class': '#4ec9b0',
}

# РљР»СЋС‡РµРІС‹Рµ СЃР»РѕРІР° Python
_KEYWORDS = (
    'def', 'class', 'if', 'else', 'elif', 'for', 'while', 'import', 'from',
    'return', 'try', 'except', 'finally', 'with', 'as', 'in', 'is', 'not',
    'and', 'or', 'True', 'False', 'None', 'pass', 'break', 'continue',
    'lambda', 'yield', 'global', 'nonlocal', 'assert', 'del', 'raise',
    'async', 'await', 'match', 'case', 'self',
)

# Р РµРіСѓР»СЏСЂРЅС‹Рµ РІС‹СЂР°Р¶РµРЅРёСЏ (РїРѕСЂСЏРґРѕРє РІР°Р¶РµРЅ: СЃС‚СЂРѕРєРё/РєРѕРјРјРµРЅС‚Р°СЂРёРё СЂР°РЅСЊС€Рµ СЃР»РѕРІ)
_RE_COMMENT = re.compile(r'#[^\n]*')
_RE_STRING = re.compile(r'(\'\'\'.*?\'\'\'|""".*?"""|\'.*?\'|".*?")', re.DOTALL)
_RE_DECORATOR = re.compile(r'@[A-Za-z_][A-Za-z0-9_\.]*')
_RE_NUMBER = re.compile(r'\b(?:0x[0-9A-Fa-f]+|\d+\.\d+|\d+)\b')
_RE_KEYWORD = re.compile(r'\b(?:' + '|'.join(_KEYWORDS) + r')\b')
_RE_FUNC = re.compile(r'\bdef\s+([A-Za-z_][A-Za-z0-9_]*)')
_RE_CLASS = re.compile(r'\bclass\s+([A-Za-z_][A-Za-z0-9_]*)')


def highlight_python(text: str) -> List[Tuple[int, int, str]]:
    """Р’РµСЂРЅСѓС‚СЊ СЃРїРёСЃРѕРє (start, end, tag) РґР»СЏ РїРѕРґСЃРІРµС‚РєРё.

    РџСЂРёРѕСЂРёС‚РµС‚ С‚РµРіРѕРІ: strings/comments > decorators > numbers > keywords.
    РџРµСЂРµРєСЂС‹РІР°СЋС‰РёРµСЃСЏ РґРёР°РїР°Р·РѕРЅС‹ РѕС‚Р±СЂР°СЃС‹РІР°СЋС‚СЃСЏ (СЃРЅР°С‡Р°Р»Р° РїРѕР±РµР¶РґР°РµС‚ Р±РѕР»РµРµ СЂР°РЅРЅРёР№).
    """
    spans: List[Tuple[int, int, str]] = []
    occupied = []

    def _add(start: int, end: int, tag: str):
        for (s, e) in occupied:
            if start < e and end > s:
                return
        spans.append((start, end, tag))
        occupied.append((start, end))

    # 1. РЎС‚СЂРѕРєРё
    for m in _RE_STRING.finditer(text):
        _add(m.start(), m.end(), 'string')

    # 2. РљРѕРјРјРµРЅС‚Р°СЂРёРё
    for m in _RE_COMMENT.finditer(text):
        _add(m.start(), m.end(), 'comment')

    # 3. Р”РµРєРѕСЂР°С‚РѕСЂС‹
    for m in _RE_DECORATOR.finditer(text):
        _add(m.start(), m.end(), 'decorator')

    # 4. Р§РёСЃР»Р°
    for m in _RE_NUMBER.finditer(text):
        _add(m.start(), m.end(), 'number')

    # 5. РРјРµРЅР° С„СѓРЅРєС†РёР№
    for m in _RE_FUNC.finditer(text):
        _add(m.start(1), m.end(1), 'function')

    # 6. РРјРµРЅР° РєР»Р°СЃСЃРѕРІ
    for m in _RE_CLASS.finditer(text):
        _add(m.start(1), m.end(1), 'class')

    # 7. РљР»СЋС‡РµРІС‹Рµ СЃР»РѕРІР°
    for m in _RE_KEYWORD.finditer(text):
        _add(m.start(), m.end(), 'keyword')

    return spans
