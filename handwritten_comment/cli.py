from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .batch import render_batch_to_dir
from .config import (
    DEFAULT_FONT_PATH,
    DEFAULT_PAPER_PATH,
    FONT_PRESETS,
    INK_PRESETS,
    PAPER_PRESETS,
    RenderConfig,
)
from .detector import parse_rules_arg
from .renderer import render_comment_to_files


def read_utf8_or_gbk(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Text file not found: {path}")
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Render natural aligned handwritten Chinese comments on ruled paper."
    )
    parser.add_argument(
        "--paper",
        type=Path,
        default=None,
        help="Custom ruled-paper image path (overrides --paper-preset)",
    )
    parser.add_argument(
        "--paper-preset",
        choices=tuple(PAPER_PRESETS.keys()),
        default="classic",
        help="Built-in stationery template preset (default: classic)",
    )
    parser.add_argument(
        "--text-file",
        type=Path,
        default=None,
        help="UTF-8 / GBK text file containing comment paragraphs or lines",
    )
    parser.add_argument(
        "--text",
        type=str,
        default=None,
        help="Inline comment string (alternative to --text-file)",
    )
    parser.add_argument(
        "--batch",
        type=Path,
        default=None,
        help="Batch CSV / JSON / JSONL file with columns like name, comment, signature, date",
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=None,
        help="Custom TrueType/OpenType handwriting font path (overrides --font-preset)",
    )
    parser.add_argument(
        "--font-preset",
        choices=tuple(FONT_PRESETS.keys()),
        default="qingping",
        help="Built-in calligraphic handwriting font preset (default: qingping)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/comment.png"),
        help="Output image path (or output directory when used with --batch)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for --batch mode (default: output/batch)",
    )
    parser.add_argument(
        "--rules",
        default="auto",
        help="'auto' to detect horizontal rules from paper image, or comma-separated y coordinates",
    )
    parser.add_argument("--left", type=int, default=None, help="Left text boundary x (default: auto)")
    parser.add_argument("--right", type=int, default=None, help="Right text boundary x (default: auto)")
    parser.add_argument(
        "--margin-padding",
        type=int,
        default=10,
        help="Inner horizontal padding from detected rule ends when left/right are auto (default: 10)",
    )
    parser.add_argument("--first-line-indent", type=int, default=48, help="First-line indent in px (default: 48)")
    parser.add_argument("--font-size", type=int, default=24, help="Font size in px (default: 24)")
    parser.add_argument("--baseline-adjust", type=int, default=2, help="Upward baseline fine-tuning in px")
    parser.add_argument("--rule-gap", type=int, default=6, help="Gap above bottom rule when --align-mode=rule")
    parser.add_argument(
        "--ink",
        type=int,
        nargs=3,
        default=None,
        metavar=("R", "G", "B"),
        help="Custom RGB ink color, e.g. --ink 49 49 49",
    )
    parser.add_argument(
        "--ink-preset",
        choices=tuple(INK_PRESETS.keys()),
        default="carbon",
        help="Named ink preset (overridden if --ink is specified)",
    )
    parser.add_argument(
        "--manual-lines",
        action="store_true",
        help="Treat each line in text-file as one physical row on paper instead of auto-wrapping paragraphs",
    )
    parser.add_argument(
        "--align-mode",
        choices=("center", "rule"),
        default="center",
        help="'center' centers text between two rules; 'rule' rests text near bottom rule like real handwriting",
    )
    parser.add_argument(
        "--jitter",
        type=float,
        default=0.0,
        help="Handwriting realism perturbation level (0.0 = mechanical, 1.0 = natural neat, 1.8 = casual)",
    )
    parser.add_argument(
        "--stroke-warp",
        type=float,
        default=None,
        help="Per-glyph 3x3 elastic mesh warp strength to prevent identical repeated glyphs (default: auto from --jitter)",
    )
    parser.add_argument(
        "--photo-scene",
        choices=("none", "sunlit", "wood", "linen"),
        default="none",
        help="Simulate smartphone overhead photo on a desk ('none', 'sunlit', 'wood', 'linen')",
    )
    parser.add_argument(
        "--photo-strength",
        type=float,
        default=1.0,
        help="Intensity of camera perspective, shadows, lighting, and sensor grain (default: 1.0)",
    )
    parser.add_argument(
        "--ragged-right",
        type=float,
        default=0.0,
        help="Natural right-margin raggedness in px (0 = auto-derived from --jitter)",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible handwriting jitter")
    parser.add_argument("--header", type=str, default=None, help="Salutation line, e.g. '张三同学：'")
    parser.add_argument(
        "--header-template",
        type=str,
        default="{name}同学：",
        help="Auto header template in --batch mode when 'name' column exists (set '' to disable)",
    )
    parser.add_argument("--signature", type=str, default=None, help="Right-aligned signature, e.g. '李老师'")
    parser.add_argument("--date", type=str, default=None, help="Right-aligned date, e.g. '2026年11月30日'")
    parser.add_argument(
        "--preserve-blank-lines",
        action="store_true",
        help="Keep empty lines in input text as blank ruled bands on paper",
    )
    parser.add_argument(
        "--no-hanging-punct",
        action="store_true",
        help="Disable slight hanging punctuation at right margin",
    )
    parser.add_argument(
        "--force-justify-last",
        action="store_true",
        help="Force full justification even on paragraph ending lines",
    )
    parser.add_argument(
        "--no-paginate",
        action="store_true",
        help="Raise an error instead of splitting into multiple pages when text exceeds one sheet",
    )
    parser.add_argument(
        "--debug-layout",
        action="store_true",
        help="Draw detected horizontal rules, margins, and baselines overlay on output image",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Launch interactive browser Web Studio for live preview & export",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host for --web server (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=7860, help="Port for --web server (default: 7860)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open system browser when launching --web",
    )
    return parser


def config_from_args(args: argparse.Namespace) -> RenderConfig:
    try:
        rules = parse_rules_arg(args.rules) if isinstance(args.rules, str) else args.rules
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc

    ink_rgb = tuple(args.ink) if args.ink is not None else INK_PRESETS[args.ink_preset]

    paper_preset_key = getattr(args, "paper_preset", "classic")
    paper_preset = PAPER_PRESETS.get(paper_preset_key)
    paper_path = Path(args.paper) if args.paper is not None else (paper_preset.path if paper_preset else DEFAULT_PAPER_PATH)

    font_preset_key = getattr(args, "font_preset", "qingping")
    font_preset = FONT_PRESETS.get(font_preset_key)
    font_path = Path(args.font) if args.font is not None else (font_preset.path if font_preset else DEFAULT_FONT_PATH)

    left_val = args.left
    right_val = args.right
    grid_val = None
    if args.paper is None and paper_preset is not None:
        if left_val is None and paper_preset.default_left is not None:
            left_val = paper_preset.default_left
        if right_val is None and paper_preset.default_right is not None:
            right_val = paper_preset.default_right
        grid_val = paper_preset.grid

    return RenderConfig(
        paper=paper_path,
        font_path=font_path,
        rules=rules,
        left=left_val,
        right=right_val,
        grid=grid_val,
        margin_padding=args.margin_padding,
        first_line_indent=args.first_line_indent,
        font_size=args.font_size,
        baseline_adjust=args.baseline_adjust,
        rule_gap=args.rule_gap,
        ink=(int(ink_rgb[0]), int(ink_rgb[1]), int(ink_rgb[2])),
        wrap_mode="manual" if args.manual_lines else "wrap",
        align_mode=args.align_mode,
        hanging_punctuation=not args.no_hanging_punct,
        preserve_blank_lines=args.preserve_blank_lines,
        force_justify_last=args.force_justify_last,
        jitter=args.jitter,
        stroke_warp=getattr(args, "stroke_warp", None),
        ragged_right=args.ragged_right,
        photo_scene=getattr(args, "photo_scene", "none"),
        photo_strength=getattr(args, "photo_strength", 1.0),
        seed=args.seed,
        header=args.header,
        signature=args.signature,
        date=args.date,
        paginate=not args.no_paginate,
        debug_layout=args.debug_layout,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.web:
        from .web import serve_web_studio

        serve_web_studio(host=args.host, port=args.port, open_browser=not args.no_browser)
        return 0

    try:
        config = config_from_args(args)
        if args.batch is not None:
            out_dir = (
                args.output_dir.resolve()
                if args.output_dir is not None
                else (
                    args.output.resolve()
                    if args.output.suffix == ""
                    else Path("output/batch").resolve()
                )
            )
            paths = render_batch_to_dir(
                args.batch,
                out_dir,
                config,
                header_template=args.header_template,
            )
            for p in paths:
                print(p)
            return 0

        if args.text is None and args.text_file is None:
            parser.error("one of --text-file, --text, --batch, or --web is required")

        raw_text = args.text if args.text is not None else read_utf8_or_gbk(args.text_file)
        output_path = args.output.resolve()
        saved_paths = render_comment_to_files(raw_text, output_path, config)
        for p in saved_paths:
            print(p)
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
