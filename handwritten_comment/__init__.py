from __future__ import annotations

from .batch import BatchRecord, load_batch_records, render_batch_to_dir
from .config import (
    DEFAULT_FONT_PATH,
    DEFAULT_PAPER_PATH,
    FONT_PRESETS,
    INK_PRESETS,
    PAPER_PRESETS,
    FontPreset,
    LayoutLine,
    PaperLayout,
    PaperPreset,
    RenderConfig,
    available_font_presets,
    available_paper_presets,
)
from .detector import auto_detect_paper, parse_rules_arg, resolve_paper_layout
from .layout import build_layout_lines, can_insert_gap, paginate_lines, wrap_paragraph
from .renderer import render_comment_images, render_comment_to_files, render_page_image, save_rendered_pages

__all__ = [
    "BatchRecord",
    "DEFAULT_FONT_PATH",
    "DEFAULT_PAPER_PATH",
    "FONT_PRESETS",
    "INK_PRESETS",
    "PAPER_PRESETS",
    "FontPreset",
    "LayoutLine",
    "PaperLayout",
    "PaperPreset",
    "RenderConfig",
    "auto_detect_paper",
    "available_font_presets",
    "available_paper_presets",
    "build_layout_lines",
    "can_insert_gap",
    "load_batch_records",
    "paginate_lines",
    "parse_rules_arg",
    "render_batch_to_dir",
    "render_comment_images",
    "render_comment_to_files",
    "render_page_image",
    "resolve_paper_layout",
    "save_rendered_pages",
    "wrap_paragraph",
]
