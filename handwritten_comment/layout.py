from __future__ import annotations

from PIL import ImageFont

from .config import LayoutLine, PaperLayout, RenderConfig

CLOSING_PUNCTUATION = set("，。！？；：、）》】」』〕〉”’…—·％.,!?;:)]}%")
OPENING_PUNCTUATION = set("（《【「『〔〈“‘([")
COMPACT_PUNCTUATION = set("，。！？；：、")
LOWER_COMPACT_PUNCTUATION = set("，。、")
TALL_COMPACT_PUNCTUATION = set("！？")


def compact_scale_for(ch: str) -> float:
    if ch == "。":
        return 0.85
    if ch in LOWER_COMPACT_PUNCTUATION:
        return 0.72
    if ch in TALL_COMPACT_PUNCTUATION:
        return 0.84
    if ch in COMPACT_PUNCTUATION:
        return 0.76
    return 1.0


def is_ascii_word_char(ch: str) -> bool:
    """Return True if ch belongs to an indivisible ASCII word/number run (e.g., AI, 2026, 98.5, GPT-4)."""
    return ch.isascii() and (ch.isalnum() or ch in "._-+/#&@")


def can_insert_gap(prev_char: str, next_char: str) -> bool:
    """Return True if justification spacing is permitted between two adjacent characters."""
    if prev_char in CLOSING_PUNCTUATION or next_char in CLOSING_PUNCTUATION:
        return False
    if prev_char in OPENING_PUNCTUATION or next_char in OPENING_PUNCTUATION:
        return False
    if is_ascii_word_char(prev_char) and is_ascii_word_char(next_char):
        return False
    if prev_char.isspace() or next_char.isspace():
        return False
    return True


def measure_char(
    ch: str,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
) -> float:
    if ch in COMPACT_PUNCTUATION:
        bbox = compact_font.getbbox(ch)
        if bbox is not None:
            ink_w = max(2.0, float(bbox[2] - bbox[0]))
            return max(font.size * 0.46, ink_w + font.size * 0.22)
        return float(compact_font.getlength(ch))
    return float(font.getlength(ch))


def measure_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
) -> float:
    return sum(measure_char(ch, font, compact_font) for ch in text)


def tokenize_paragraph(text: str) -> list[str]:
    """Split text into indivisible atomic tokens (keeping ASCII words/numbers intact)."""
    tokens: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if is_ascii_word_char(ch):
            j = i + 1
            while j < n and is_ascii_word_char(text[j]):
                j += 1
            tokens.append(text[i:j])
            i = j
        else:
            tokens.append(ch)
            i += 1
    return tokens


def load_raw_text(text_file_content: str) -> list[str]:
    """Normalize line endings and strip BOM if present."""
    cleaned = text_file_content.lstrip("\ufeff")
    return cleaned.splitlines()


def wrap_paragraph(
    paragraph: str,
    box_width: int,
    first_line_indent: int,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
    *,
    hanging_punctuation: bool = True,
    force_justify_last: bool = False,
) -> list[LayoutLine]:
    """Wrap a single paragraph into LayoutLines obeying CJK Kinsoku Shori (避头尾) rules."""
    clean_para = paragraph.strip().lstrip("\u3000")
    if not clean_para:
        return [LayoutLine(text="", is_blank=True)]

    tokens = tokenize_paragraph(clean_para)
    lines_tokens: list[list[str]] = []
    idx = 0
    total = len(tokens)

    while idx < total:
        is_first = len(lines_tokens) == 0
        indent = first_line_indent if is_first else 0
        avail = box_width - indent
        if avail <= font.size:
            raise ValueError(
                f"Available line width ({avail}px) is too narrow for font_size={font.size}px"
            )

        current: list[str] = []
        current_w = 0.0

        # Skip leading spaces on wrapped continuation lines
        while idx < total and not current and tokens[idx].isspace():
            idx += 1
        if idx >= total:
            break

        while idx < total:
            tok = tokens[idx]
            tok_w = measure_text(tok, font, compact_font)

            if current_w + tok_w <= avail:
                current.append(tok)
                current_w += tok_w
                idx += 1
                continue

            # Single oversized token (e.g., very long URL) -> split character by character
            if not current:
                sub = ""
                sub_w = 0.0
                for ch in tok:
                    cw = measure_char(ch, font, compact_font)
                    if sub and sub_w + cw > avail:
                        break
                    sub += ch
                    sub_w += cw
                current.append(sub)
                remaining = tok[len(sub) :]
                if remaining:
                    tokens[idx] = remaining
                else:
                    idx += 1
            break

        # Kinsoku Rule 1 (避头): Next token is closing punctuation -> hang or push last token down
        if idx < total and tokens[idx] in CLOSING_PUNCTUATION:
            punct_runs: list[str] = []
            peek = idx
            while peek < total and tokens[peek] in CLOSING_PUNCTUATION:
                punct_runs.append(tokens[peek])
                peek += 1
            punct_str = "".join(punct_runs)
            punct_w = measure_text(punct_str, font, compact_font)

            hang_limit = (
                compact_font.size * 0.85
                if hanging_punctuation and all(ch in COMPACT_PUNCTUATION for ch in punct_str)
                else 0.0
            )
            if current_w + punct_w <= avail + hang_limit:
                current.extend(punct_runs)
                idx = peek
            elif len(current) > 1:
                # Pop last non-opening token back to carry over with the closing punctuation
                popped = current.pop()
                idx -= 1
                tokens[idx] = popped
                while len(current) > 1 and current[-1] in OPENING_PUNCTUATION:
                    popped_open = current.pop()
                    idx -= 1
                    tokens[idx] = popped_open

        # Kinsoku Rule 2 (避尾): Current line ends with opening punctuation -> push to next line
        if idx < total and len(current) > 1 and current[-1] in OPENING_PUNCTUATION:
            trailing_open: list[str] = []
            while len(current) > 1 and current[-1] in OPENING_PUNCTUATION:
                trailing_open.append(current.pop())
            for item in trailing_open:
                idx -= 1
                tokens[idx] = item

        lines_tokens.append(current)

    result: list[LayoutLine] = []
    num_lines = len(lines_tokens)
    for line_idx, tok_list in enumerate(lines_tokens):
        line_str = "".join(tok_list).rstrip()
        is_first = line_idx == 0
        is_last = line_idx == num_lines - 1
        indent = first_line_indent if is_first else 0
        result.append(
            LayoutLine(
                text=line_str,
                indent=indent,
                justify=(not is_last) or force_justify_last,
                align="left",
            )
        )
    return result


def build_layout_lines(
    raw_text: str,
    paper_layout: PaperLayout,
    config: RenderConfig,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
) -> list[LayoutLine]:
    """Build complete sequence of LayoutLines including header, body, and signature/date."""
    box_width = paper_layout.text_width
    layout_lines: list[LayoutLine] = []

    if config.header and config.header.strip():
        header_text = config.header.strip()
        if measure_text(header_text, font, compact_font) > box_width:
            raise ValueError(f"Header is too long for text box: {header_text}")
        layout_lines.append(LayoutLine(text=header_text, indent=0, justify=False, align="left"))

    raw_rows = load_raw_text(raw_text)
    if config.wrap_mode == "manual":
        non_empty_seen = False
        manual_rows: list[str] = []
        for row in raw_rows:
            stripped = row.strip()
            if stripped:
                non_empty_seen = True
                manual_rows.append(row)
            elif config.preserve_blank_lines:
                manual_rows.append("")
        if not non_empty_seen:
            raise ValueError("text does not contain any non-empty lines")

        total_manual = len(manual_rows)
        for idx, row in enumerate(manual_rows):
            has_explicit_indent = row.startswith(("\u3000\u3000", "    ", "  "))
            clean_row = row.strip()
            if not clean_row:
                layout_lines.append(LayoutLine(text="", is_blank=True))
                continue
            indent = (
                config.first_line_indent
                if (idx == 0 or has_explicit_indent)
                else 0
            )
            avail = box_width - indent
            nat_w = measure_text(clean_row, font, compact_font)
            if nat_w > avail:
                raise ValueError(f"line is too long for the configured text box: {clean_row}")
            is_last = idx == total_manual - 1
            should_justify = (
                config.force_justify_last
                if is_last
                else (nat_w >= avail * 0.65)
            )
            # In manual mode, keep full-looking last lines justified (>82% width) unless short
            if is_last and not config.force_justify_last and nat_w >= avail * 0.82:
                should_justify = True
            layout_lines.append(
                LayoutLine(
                    text=clean_row,
                    indent=indent,
                    justify=should_justify,
                    align="left",
                )
            )
    else:
        paragraphs: list[str] = []
        for row in raw_rows:
            if row.strip():
                paragraphs.append(row)
            elif config.preserve_blank_lines:
                paragraphs.append("")
        if not any(p.strip() for p in paragraphs):
            raise ValueError("text does not contain any non-empty lines")

        for para in paragraphs:
            if not para.strip():
                layout_lines.append(LayoutLine(text="", is_blank=True))
            else:
                layout_lines.extend(
                    wrap_paragraph(
                        para,
                        box_width=box_width,
                        first_line_indent=config.first_line_indent,
                        font=font,
                        compact_font=compact_font,
                        hanging_punctuation=config.hanging_punctuation,
                        force_justify_last=config.force_justify_last,
                    )
                )

    sig = config.signature.strip() if config.signature else ""
    dt = config.date.strip() if config.date else ""
    if sig or dt:
        bands = paper_layout.band_count
        rem_on_page = (bands - (len(layout_lines) % bands)) % bands if bands > 0 else 2
        combined = f"{sig}  {dt}".strip()
        if sig and dt and rem_on_page != 1 and measure_text(sig, font, compact_font) <= box_width:
            layout_lines.append(LayoutLine(text=sig, indent=0, justify=False, align="right"))
            layout_lines.append(LayoutLine(text=dt, indent=0, justify=False, align="right"))
        elif measure_text(combined, font, compact_font) <= box_width:
            layout_lines.append(LayoutLine(text=combined, indent=0, justify=False, align="right"))
        else:
            if sig:
                layout_lines.append(LayoutLine(text=sig, indent=0, justify=False, align="right"))
            if dt:
                layout_lines.append(LayoutLine(text=dt, indent=0, justify=False, align="right"))

    return layout_lines


def paginate_lines(
    lines: list[LayoutLine],
    bands_per_page: int,
    *,
    allow_pagination: bool = True,
) -> list[list[LayoutLine]]:
    """Split LayoutLines into pages of size bands_per_page."""
    if bands_per_page < 1:
        raise ValueError("Paper layout must have at least 1 writing band")
    if len(lines) <= bands_per_page:
        return [lines]
    if not allow_pagination:
        raise ValueError(
            f"text has {len(lines)} lines, but paper has {bands_per_page} writing bands "
            f"(enable pagination or shorten the text)"
        )
    return [
        lines[i : i + bands_per_page]
        for i in range(0, len(lines), bands_per_page)
    ]
