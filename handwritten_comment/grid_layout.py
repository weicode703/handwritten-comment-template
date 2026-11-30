from __future__ import annotations

from dataclasses import dataclass

from .config import GridGeometry, RenderConfig
from .layout import (
    CLOSING_PUNCTUATION,
    OPENING_PUNCTUATION,
    is_ascii_word_char,
    load_raw_text,
)


@dataclass(slots=True)
class GridCellItem:
    """Content placed inside one cell (row, col) of squared manuscript paper."""

    row: int
    col: int
    text: str                    # 1 CJK char, or 1-2 half-width ASCII chars
    hanging_punct: str = ""      # Optional closing punctuation hung at lower-right edge


def _tokenize_to_grid_units(paragraph: str) -> list[str]:
    """Convert paragraph characters into 1-cell units (packing pairs of ASCII chars into 1 cell)."""
    units: list[str] = []
    i = 0
    n = len(paragraph)
    while i < n:
        ch = paragraph[i]
        if ch.isspace():
            i += 1
            continue
        if is_ascii_word_char(ch):
            # Pack up to 2 consecutive half-width ASCII characters into 1 manuscript cell (e.g. 'AI', '20', '26')
            if i + 1 < n and is_ascii_word_char(paragraph[i + 1]):
                units.append(paragraph[i : i + 2])
                i += 2
            else:
                units.append(ch)
                i += 1
        else:
            units.append(ch)
            i += 1
    return units


def build_grid_pages(
    raw_text: str,
    grid: GridGeometry,
    config: RenderConfig,
) -> list[list[GridCellItem]]:
    """Lay out header, paragraphs, signature, and date onto squared manuscript cells across pages."""
    cols = grid.cols
    rows_per_page = grid.rows
    indent_cells = max(0, round(config.first_line_indent / 24.0))

    # Each logical row is a list of up to `cols` GridCellItem entries (col index 0..cols-1)
    logical_rows: list[list[GridCellItem]] = []

    def append_units_as_rows(units: list[str], *, first_indent: int = 0, right_align: bool = False) -> None:
        if not units:
            logical_rows.append([])
            return

        if right_align and len(units) <= cols:
            start_col = max(0, cols - len(units))
            r_idx = len(logical_rows)
            logical_rows.append(
                [GridCellItem(row=r_idx, col=start_col + k, text=u) for k, u in enumerate(units)]
            )
            return

        idx = 0
        total = len(units)
        is_first_row = True
        while idx < total:
            col = min(cols - 1, first_indent) if is_first_row else 0
            is_first_row = False
            r_idx = len(logical_rows)
            cur_row: list[GridCellItem] = []

            while idx < total and col < cols:
                u = units[idx]
                # Kinsoku 避尾: Do not strand opening punctuation in the very last column
                if col == cols - 1 and u in OPENING_PUNCTUATION and (col > 0 or len(cur_row) > 0):
                    break
                cur_row.append(GridCellItem(row=r_idx, col=col, text=u))
                col += 1
                idx += 1

            # Kinsoku 避头: If next unit is closing punctuation right after row end, hang on last cell
            if idx < total and cur_row and len(units[idx]) == 1 and units[idx] in CLOSING_PUNCTUATION:
                cur_row[-1].hanging_punct += units[idx]
                idx += 1
                # Also absorb paired closing quote/bracket if immediately following (e.g. 。”)
                if idx < total and len(units[idx]) == 1 and units[idx] in CLOSING_PUNCTUATION:
                    cur_row[-1].hanging_punct += units[idx]
                    idx += 1

            logical_rows.append(cur_row)

    if config.header and config.header.strip():
        append_units_as_rows(_tokenize_to_grid_units(config.header.strip()), first_indent=0)

    raw_lines = load_raw_text(raw_text)
    has_content = False
    for line in raw_lines:
        stripped = line.strip().lstrip("\u3000")
        if stripped:
            has_content = True
            append_units_as_rows(_tokenize_to_grid_units(stripped), first_indent=indent_cells)
        elif config.preserve_blank_lines:
            logical_rows.append([])

    if not has_content and not (config.header or config.signature or config.date):
        raise ValueError("正文内容为空")

    sig = config.signature.strip() if config.signature else ""
    dt = config.date.strip() if config.date else ""
    if sig:
        append_units_as_rows(_tokenize_to_grid_units(sig), right_align=True)
    if dt:
        append_units_as_rows(_tokenize_to_grid_units(dt), right_align=True)

    if not logical_rows:
        return [[]]

    if len(logical_rows) > rows_per_page and not config.paginate:
        raise ValueError(
            f"文稿共占 {len(logical_rows)} 行方格，超出单页容量 {rows_per_page} 行（可开启自动分页）"
        )

    pages: list[list[GridCellItem]] = []
    for page_start in range(0, len(logical_rows), rows_per_page):
        slice_rows = logical_rows[page_start : page_start + rows_per_page]
        page_cells: list[GridCellItem] = []
        for local_r, row_cells in enumerate(slice_rows):
            for cell in row_cells:
                page_cells.append(
                    GridCellItem(
                        row=local_r,
                        col=cell.col,
                        text=cell.text,
                        hanging_punct=cell.hanging_punct,
                    )
                )
        pages.append(page_cells)
    return pages
