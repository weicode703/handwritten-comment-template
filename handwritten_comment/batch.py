from __future__ import annotations

import csv
from dataclasses import dataclass, replace
import io
import json
from pathlib import Path
import re
from PIL import Image

from .config import RenderConfig
from .detector import resolve_paper_layout
from .renderer import render_comment_images, save_rendered_pages

_COMMENT_KEYS = ("comment", "评语", "text", "content", "正文", "内容")
_NAME_KEYS = ("name", "姓名", "student", "学生", "学号")
_HEADER_KEYS = ("header", "抬头", "称呼")
_SIGNATURE_KEYS = ("signature", "落款", "署名", "teacher", "老师", "教师")
_DATE_KEYS = ("date", "日期", "time", "时间")
_FILENAME_KEYS = ("filename", "文件名", "output", "file")

_ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


@dataclass(slots=True)
class BatchRecord:
    comment: str
    name: str = ""
    header: str | None = None
    signature: str | None = None
    date: str | None = None
    filename: str | None = None


def _pick_first(row: dict[str, str], keys: tuple[str, ...]) -> str:
    lower_map = {str(k).strip().lower(): str(v).strip() for k, v in row.items() if v is not None}
    for key in keys:
        val = lower_map.get(key.lower(), "")
        if val:
            return val
    return ""


def _read_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def sanitize_filename(stem: str) -> str:
    cleaned = _ILLEGAL_FILENAME_CHARS.sub("_", stem.strip()).strip(". ")
    return cleaned or "comment"


def load_batch_records(batch_file: Path) -> list[BatchRecord]:
    """Load batch comment records from .csv, .json, or .jsonl (UTF-8 / UTF-8-BOM / GB18030)."""
    if not batch_file.is_file():
        raise FileNotFoundError(f"Batch input file not found: {batch_file}")

    text = _read_text_with_fallback(batch_file)
    suffix = batch_file.suffix.lower()
    raw_rows: list[dict[str, str]] = []

    if suffix == ".json":
        parsed = json.loads(text)
        if not isinstance(parsed, list):
            raise ValueError("JSON batch file must contain a top-level list of objects")
        raw_rows = [{str(k): str(v) for k, v in item.items() if v is not None} for item in parsed]
    elif suffix == ".jsonl":
        for line in text.splitlines():
            if line.strip():
                obj = json.loads(line)
                raw_rows.append({str(k): str(v) for k, v in obj.items() if v is not None})
    else:
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            raw_rows.append({str(k): str(v) for k, v in row.items() if k is not None and v is not None})

    records: list[BatchRecord] = []
    for idx, row in enumerate(raw_rows, start=1):
        comment = _pick_first(row, _COMMENT_KEYS)
        if not comment:
            continue
        name = _pick_first(row, _NAME_KEYS)
        header = _pick_first(row, _HEADER_KEYS) or None
        signature = _pick_first(row, _SIGNATURE_KEYS) or None
        date = _pick_first(row, _DATE_KEYS) or None
        filename = _pick_first(row, _FILENAME_KEYS) or None
        records.append(
            BatchRecord(
                comment=comment,
                name=name,
                header=header,
                signature=signature,
                date=date,
                filename=filename or (f"{idx:03d}_{name}" if name else f"comment_{idx:03d}"),
            )
        )

    if not records:
        raise ValueError(
            f"No valid comment records found in {batch_file} "
            f"(expected column such as 'comment' or '评语')"
        )
    return records


def render_batch_to_dir(
    batch_file: Path,
    output_dir: Path,
    base_config: RenderConfig,
    *,
    header_template: str = "{name}同学：",
) -> list[Path]:
    """Render all records in batch_file to output_dir, reusing loaded paper image and layout."""
    base_config.validate()
    records = load_batch_records(batch_file)
    output_dir.mkdir(parents=True, exist_ok=True)

    cached_paper = Image.open(base_config.paper).convert("RGB")
    cached_layout = resolve_paper_layout(cached_paper, base_config)

    generated: list[Path] = []
    for idx, rec in enumerate(records):
        effective_header = rec.header
        if effective_header is None:
            if base_config.header:
                effective_header = base_config.header.format(name=rec.name) if "{name}" in base_config.header else base_config.header
            elif rec.name and header_template:
                effective_header = header_template.format(name=rec.name)

        effective_sig = rec.signature if rec.signature is not None else base_config.signature
        effective_date = rec.date if rec.date is not None else base_config.date
        row_seed = (base_config.seed + idx * 131) if base_config.seed is not None else None

        item_config = replace(
            base_config,
            header=effective_header,
            signature=effective_sig,
            date=effective_date,
            seed=row_seed,
        )

        images, _ = render_comment_images(
            rec.comment,
            item_config,
            cached_paper=cached_paper,
            cached_layout=cached_layout,
        )
        stem = sanitize_filename(Path(rec.filename or f"comment_{idx + 1:03d}").stem)
        out_path = output_dir / f"{stem}.png"
        generated.extend(save_rendered_pages(images, out_path))

    return generated
