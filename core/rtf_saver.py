# -*- coding: utf-8 -*-
"""Сохранение размеченного текста в формат RTF.

Модуль не зависит от tkinter: на вход он получает уже нормализованные
абзацы (Paragraph) из кусочков (Span), а на выходе — файл .rtf,
который понимают WordPad и Word.

Соглашения:
    * Размер шрифта в RTF задаётся в полупунктах: 12 pt -> \fs24.
    * Заголовки H1/H2/H3 имеют фиксированные размеры (18/16/14 pt)
      и всегда жирные. H4 пока не поддерживается — оставлен на будущее.
    * Обычный текст использует размер из Span.size (10/12/14/16/18).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


# ---------------------------------------------------------------------------
# Стандартные размеры заголовков (в пунктах)
# ---------------------------------------------------------------------------

HEADING_SIZES = {
    1: 18,   # H1
    2: 16,   # H2
    3: 14,   # H3
    # 4: 12  # H4 — пока не делаем, оставлено на будущее
}

DEFAULT_FONT = "Consolas"
DEFAULT_SIZE = 10


# ---------------------------------------------------------------------------
# Модель данных
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Span:
    """Кусочек текста с одинаковыми стилями."""

    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    size: int = DEFAULT_SIZE      # в пунктах: 10/12/14/16/18
    heading: int = 0              # 0 — обычный текст, 1..3 — H1..H3


@dataclass(frozen=True)
class Paragraph:
    """Абзац: набор Span'ов, идущих подряд."""

    spans: tuple[Span, ...] = field(default_factory=tuple)

    @classmethod
    def from_text(cls, text: str, **style) -> "Paragraph":
        """Удобный конструктор: один Span на весь абзац."""
        return cls(spans=(Span(text=text, **style),))


# ---------------------------------------------------------------------------
# Внутренние помощники
# ---------------------------------------------------------------------------

def _escape_rtf(text: str) -> str:
    """Экранирует спецсимволы RTF и переводит не-ASCII в \\uN?."""
    result = []
    for ch in text:
        code = ord(ch)
        if ch == "\\":
            result.append(r"\\")
        elif ch == "{":
            result.append(r"\{")
        elif ch == "}":
            result.append(r"\}")
        elif ch == "\n":
            result.append(r"\line ")
        elif ch == "\t":
            result.append(r"\tab ")
        elif code < 128:
            result.append(ch)
        else:
            # RTF ожидает знаковый 16-битный код
            signed = code if code < 0x8000 else code - 0x10000
            result.append(rf"\u{signed}?")
    return "".join(result)


def _span_rtf(span: Span) -> str:
    """Превратить один Span в RTF-фрагмент."""
    # Заголовок имеет приоритет над полем size.
    if span.heading in HEADING_SIZES:
        size_pt = HEADING_SIZES[span.heading]
        bold = True
        italic = span.italic
        underline = span.underline
    else:
        size_pt = span.size if span.size else DEFAULT_SIZE
        bold = span.bold
        italic = span.italic
        underline = span.underline

    size_half = size_pt * 2

    # Управляющие слова RTF: включение — \b \i \ul, выключение — \b0 \i0 \ulnone
    parts = [rf"\fs{size_half}"]
    if bold:
        parts.append(r"\b")
    if italic:
        parts.append(r"\i")
    if underline:
        parts.append(r"\ul")

    parts.append(" ")
    parts.append(_escape_rtf(span.text))
    parts.append(r"\b0\i0\ulnone ")   # сброс стилей после фрагмента

    return "".join(parts)


def _paragraph_rtf(paragraph: Paragraph) -> str:
    """Превратить Paragraph в RTF-фрагмент (заканчивается \\par)."""
    if not paragraph.spans:
        return r"\par" + "\n"
    body = "".join(_span_rtf(span) for span in paragraph.spans)
    return body + r"\par" + "\n"


# ---------------------------------------------------------------------------
# Публичное API
# ---------------------------------------------------------------------------

def to_rtf(paragraphs: Iterable[Paragraph]) -> str:
    """Собрать RTF-строку из абзацев."""
    header = (
        r"{\rtf1\ansi\ansicpg1251\deff0"
        "\n"
        rf"{{\fonttbl{{\f0\fmodern {DEFAULT_FONT};}}}}"
        "\n"
        r"\f0\fs20 "
    )
    body = "".join(_paragraph_rtf(p) for p in paragraphs)
    return header + body + "}\n"


def save_rtf(path: str | Path, paragraphs: Iterable[Paragraph]) -> Path:
    """Сохранить абзацы в RTF-файл. Возвращает фактический путь."""
    path = Path(path)
    if path.suffix.lower() != ".rtf":
        path = path.with_suffix(".rtf")
    path.write_text(to_rtf(paragraphs), encoding="ascii", errors="replace")
    return path