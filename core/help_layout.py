"""Разметка страниц справки: разбор блоков, встроенные сегменты, перенос.

Чистая логика без tkinter — по конвенции проекта вынесена из ui/help_window.py.
"""

import re

GAP_CHARS = 2          # распорка между колонками таблицы, в символах
_MIN_WRAP = 40         # минимальная ширина переноса обычного текста
_DEFAULT_WRAP = 80     # ширина переноса, пока окно ещё не отображено

_E = re.escape
_LB, _RB, _LP, _RP = _E('['), _E(']'), _E('('), _E(')')
_LINK_RE = re.compile(
    _LB + r'([^' + _RB + r']+)'
    + _RB + _LP + r'([^' + _RP + r']+)' + _RP
)
_H1_RE = re.compile(r'^#\s+(.*)$')
_H2_RE = re.compile(r'^##\s+(.*)$')
_H3_RE = re.compile(r'^###\s+(.*)$')
_BULLET_RE = re.compile(r'^-\s+(.*)$')
_NUM_RE = re.compile(r'^(\d+)[.)]\s+(.*)$')
_FENCE_RE = re.compile(r'^\s*(```|~~~)')
_TOKEN_RE = re.compile(r'\s*\S+|\s+')


class Segment:
    """Кусок строки: видимый текст и цель ссылки (None для обычного текста)."""

    __slots__ = ('target', 'text')

    def __init__(self, text, target=None):
        self.text = text
        self.target = target

    def __eq__(self, other):
        if not isinstance(other, Segment):
            return NotImplemented
        return self.text == other.text and self.target == other.target

    def __hash__(self):
        return hash((self.text, self.target))

    def __repr__(self):
        return f'Segment({self.text!r}, {self.target!r})'


class Block:
    """Блок страницы: заголовок, абзац, список, код или таблица."""
    __slots__ = ('kind', 'number', 'rows', 'text')

    def __init__(self, kind, text='', rows=None, number=None):
        self.kind = kind
        self.text = text
        self.rows = list(rows) if rows else []
        self.number = number


def _strip_markers(chunk):
    """Снимает маркеры **жирного** и `кода`, не трогая ссылки."""
    return chunk.replace('**', '').replace('`', '')


def _split_links(text):
    """Разделяет строку на сегменты по ссылкам, остальное — как есть."""
    segments = []
    pos = 0
    for match in _LINK_RE.finditer(text):
        if match.start() > pos:
            segments.append(Segment(text[pos:match.start()], None))
        segments.append(Segment(match.group(1), match.group(2)))
        pos = match.end()
    if pos < len(text):
        segments.append(Segment(text[pos:], None))
    return [s for s in segments if s.text]


def inline_segments(text):
    """Сегменты строки: ссылки атомарны, маркеры жирного и кода сняты."""
    segments = []
    for seg in _split_links(text):
        if seg.target is None:
            seg.text = _strip_markers(seg.text)
        if seg.text:
            segments.append(seg)
    return segments


def cell_segments(cell):
    """Сегменты ячейки таблицы: то же, что inline_segments."""
    return inline_segments(cell)


def visual_len(cell):
    """Видимая длина ячейки: метка ссылки вместо полной разметки."""
    return len(_strip_markers(_LINK_RE.sub(r'\1', cell)))


def _tokenize(segments):
    """Слова с приставленными пробелами; ссылки — цельные токены."""
    tokens = []
    for seg in segments:
        if seg.target is not None:
            tokens.append((seg.text, seg.target))
        else:
            for part in _TOKEN_RE.findall(seg.text):
                tokens.append((part, None))
    return tokens


def wrap_segments(text, width, prefix='', indent='', verbatim=False):
    """Переносит строку по ширине; ссылки не разрезаются.

    Возвращает список строк, каждая — список Segment.
    verbatim=True — дословный режим для кода: строки не парсятся на
    ссылки и маркеры, переносятся только по переводам строк.
    Многострочный текст обрабатывается так же.
    """
    if verbatim or '\n' in text:
        result = []
        for line in text.split('\n'):
            result.append([Segment(line, None)] if line.strip() else [])
        return result

    tokens = _tokenize(inline_segments(text))
    lines = []
    cur = []
    cur_len = 0
    line_idx = 0

    for tok, target in tokens:
        if tok.isspace():
            if cur:
                cur.append((tok, target))
            continue
        if not cur and target is None:
            tok = tok.lstrip()
            if not tok:
                continue
        limit = max(width - (len(prefix) if line_idx == 0 else len(indent)), 1)
        if cur and cur_len + len(tok) > limit:
            while cur:
                last_tok, last_tgt = cur[-1]
                if last_tgt is None and last_tok.isspace():
                    cur.pop()
                else:
                    break
            lines.append(cur)
            cur = []
            cur_len = 0
            line_idx += 1
            if target is None:
                tok = tok.lstrip()
                if not tok:
                    continue
        cur.append((tok, target))
        cur_len += len(tok)

    if cur:
        lines.append(cur)
    if not lines:
        lines.append([])

    out = []
    for idx, line_tokens in enumerate(lines):
        merged = []
        pre = prefix if idx == 0 else indent
        if pre:
            merged.append(Segment(pre, None))
        for tok, target in line_tokens:
            if merged and merged[-1].target == target:
                merged[-1].text += tok
            else:
                merged.append(Segment(tok, target))
        out.append(merged)
    return out


def list_prefix(block):
    """Префикс первой строки и отступ продолжений для блока-списка."""
    if block.kind == 'bullet':
        return '  \u2022  ', '      '
    if block.kind == 'numbered':
        prefix = f'{block.number}. '
        return prefix, ' ' * len(prefix)
    return '', ''


def parse_table(raw):
    """Разбирает строки таблицы; разделитель |---| пропускается."""
    rows = []
    for line in raw:
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and all(set(c) <= set('-: ') and c for c in cells):
            continue
        rows.append(cells)
    return rows


def table_widths(rows):
    """Ширины колонок по видимой длине ячеек."""
    ncols = max((len(r) for r in rows), default=0)
    widths = [0] * ncols
    for r in rows:
        for j, cell in enumerate(r):
            widths[j] = max(widths[j], visual_len(cell))
    return widths


def chars_for_width(width_px, char_px):
    """Ширина переноса в символах для текущей ширины окна в пикселях."""
    if width_px <= 1:
        return _DEFAULT_WRAP
    return max(_MIN_WRAP, (width_px - 20) // max(char_px, 1))


def should_rerender(last_width, width):
    """Первое событие Configure перерисовывает всегда; дальше — порог 10 px."""
    if not last_width:
        return True
    return abs(width - last_width) > 10


def parse_blocks(lines):
    """Разбирает строки страницы на блоки.

    Соседние непустые строки сливаются в один блок (абзац, пункт списка,
    цепочка ссылок); пустая строка, заголовок, маркер списка, таблица
    или ограждение кода блок разрывают. Код сохраняется дословно.
    Раздел «Источник» и всё после него в разбор не попадает.
    """
    blocks = []
    cur_kind = None
    cur_parts = []
    cur_number = None
    in_code = False
    code_parts = []

    def flush():
        nonlocal cur_kind, cur_parts, cur_number
        if cur_kind == 'table':
            blocks.append(Block('table', rows=cur_parts))
        elif cur_kind == 'code':
            blocks.append(Block('code', text='\n'.join(cur_parts)))
        elif cur_kind is not None:
            text = ' '.join(p for p in cur_parts if p)
            if text:
                blocks.append(Block(
                    cur_kind, text=_strip_markers(text), number=cur_number))
        cur_kind = None
        cur_parts = []
        cur_number = None

    for raw in lines:
        stripped = raw.strip()

        if in_code:
            if _FENCE_RE.match(stripped):
                if code_parts:
                    blocks.append(Block('code', text='\n'.join(code_parts)))
                in_code = False
                code_parts = []
            else:
                code_parts.append(raw)
            continue

        if _FENCE_RE.match(stripped):
            flush()
            in_code = True
            code_parts = []
            continue

        if stripped.startswith('#') and stripped.lstrip('#').strip() == 'Источник':
            flush()
            break

        if not stripped:
            flush()
            continue

        if stripped.startswith('|'):
            if cur_kind != 'table':
                flush()
                cur_kind = 'table'
            cur_parts.append(raw)
            continue

        m = _H3_RE.match(stripped)
        if m:
            flush()
            blocks.append(Block('h3', text=_strip_markers(m.group(1).strip())))
            continue
        m = _H2_RE.match(stripped)
        if m:
            flush()
            blocks.append(Block('h2', text=_strip_markers(m.group(1).strip())))
            continue
        m = _H1_RE.match(stripped)
        if m:
            flush()
            blocks.append(Block('h1', text=_strip_markers(m.group(1).strip())))
            continue

        m = _BULLET_RE.match(stripped)
        if m:
            flush()
            cur_kind = 'bullet'
            cur_parts = [m.group(1).strip()]
            continue

        m = _NUM_RE.match(stripped)
        if m:
            flush()
            cur_kind = 'numbered'
            cur_number = m.group(1)
            cur_parts = [m.group(2).strip()]
            continue

        if cur_kind is None:
            cur_kind = 'paragraph'
            cur_parts = [stripped]
        else:
            cur_parts.append(stripped)

    if in_code:
        blocks.append(Block('code', text='\n'.join(code_parts)))
    flush()
    return blocks