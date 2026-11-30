from __future__ import annotations

import argparse
from pathlib import Path

from handwritten_comment.cli import config_from_args, main as cli_main, read_utf8_or_gbk
from handwritten_comment.detector import parse_rules_arg
from handwritten_comment.renderer import render_comment_to_files

DEFAULT_RULES = "auto"


def parse_rules(value: str) -> list[int]:
    """Backwards-compatible helper for parsing explicit comma-separated rule y coordinates."""
    parsed = parse_rules_arg(value)
    if parsed is None:
        raise argparse.ArgumentTypeError("explicit rules string expected")
    return parsed


def load_lines(text_file: Path) -> list[str]:
    """Backwards-compatible line loader supporting UTF-8, UTF-8 BOM, and GB18030."""
    lines = [line.strip() for line in read_utf8_or_gbk(text_file).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        raise ValueError("text file does not contain any non-empty lines")
    return lines


def render(args: argparse.Namespace) -> Path:
    """Backwards-compatible render function accepting an argparse.Namespace."""
    config = config_from_args(args)
    raw_text = args.text if getattr(args, "text", None) is not None else read_utf8_or_gbk(args.text_file)
    paths = render_comment_to_files(raw_text, Path(args.output).resolve(), config)
    return paths[0]


def main() -> None:
    raise SystemExit(cli_main())


if __name__ == "__main__":
    main()
