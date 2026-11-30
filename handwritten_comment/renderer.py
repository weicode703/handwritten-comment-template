from __future__ import annotations

from functools import lru_cache
import math
from pathlib import Path
import random
from PIL import Image, ImageChops, ImageDraw, ImageFont

from .config import LayoutLine, PaperLayout, RenderConfig
from .detector import resolve_paper_layout
from .layout import (
    COMPACT_PUNCTUATION,
    LOWER_COMPACT_PUNCTUATION,
    TALL_COMPACT_PUNCTUATION,
    build_layout_lines,
    can_insert_gap,
    compact_scale_for,
    is_ascii_word_char,
    measure_char,
    paginate_lines,
)

REFERENCE_GLYPHS = "国永师善学AI"


@lru_cache(maxsize=64)
def get_cached_font(font_path_str: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(font_path_str, max(6, size))


def compute_reference_bottom(font: ImageFont.FreeTypeFont) -> int:
    bbox = font.getbbox(REFERENCE_GLYPHS)
    return int(bbox[3])


def _clamp_byte(val: float) -> int:
    return max(0, min(255, int(round(val))))


def _blend_ink_onto_paper(paper_rgb: Image.Image, ink_rgba: Image.Image) -> Image.Image:
    """Composite RGBA ink onto paper with subtle multiply blending so paper lines/grain show naturally."""
    base_rgba = paper_rgb.convert("RGBA")
    # Create a multiply-blended RGB version where ink interacts with underlying paper tone/rules
    ink_rgb_on_white = Image.new("RGB", paper_rgb.size, (255, 255, 255))
    ink_rgb_on_white.paste(ink_rgba.convert("RGB"), mask=ink_rgba.getchannel("A"))
    multiplied = ImageChops.multiply(paper_rgb, ink_rgb_on_white)

    # Blend 65% multiply + 35% normal alpha composite so dark inks stay rich even on tinted paper
    normal_comp = Image.alpha_composite(base_rgba, ink_rgba).convert("RGB")
    return Image.blend(normal_comp, multiplied, alpha=0.65)


def _draw_line_crisp(
    draw: ImageDraw.ImageDraw,
    line_item: LayoutLine,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
    paper_layout: PaperLayout,
    y: int,
    config: RenderConfig,
) -> None:
    text = line_item.text
    if not text or line_item.is_blank:
        return

    widths = [measure_char(ch, font, compact_font) for ch in text]
    natural_width = sum(widths)

    left = paper_layout.left + line_item.indent
    right = paper_layout.right

    if line_item.align == "right":
        start_x = max(float(paper_layout.left), float(right) - natural_width)
        extra = 0.0
    else:
        start_x = float(left)
        if line_item.justify and len(text) > 1:
            slots = sum(can_insert_gap(a, b) for a, b in zip(text, text[1:]))
            extra = (right - left - natural_width) / slots if slots > 0 else 0.0
            # Avoid negative squeeze beyond tiny hanging-punctuation tolerance
            extra = max(-1.2, extra)
        else:
            extra = 0.0

    rgba_fill = (*config.ink, 250)
    x = start_x
    font_path_str = str(config.font_path.resolve())
    for idx, (ch, w) in enumerate(zip(text, widths)):
        if ch in COMPACT_PUNCTUATION:
            cfont = get_cached_font(font_path_str, max(8, round(config.font_size * compact_scale_for(ch))))
            if ch in LOWER_COMPACT_PUNCTUATION:
                ratio = 0.36
            elif ch in TALL_COMPACT_PUNCTUATION:
                ratio = 0.12
            else:
                ratio = 0.20
            py = y + round(config.font_size * ratio)
            draw.text((round(x), py), ch, font=cfont, fill=rgba_fill)
        else:
            draw.text((round(x), y), ch, font=font, fill=rgba_fill)
        x += w
        if idx < len(text) - 1 and extra != 0.0 and can_insert_gap(ch, text[idx + 1]):
            x += extra


def _draw_line_realistic(
    canvas_2x: Image.Image,
    line_item: LayoutLine,
    font_path_str: str,
    font: ImageFont.FreeTypeFont,
    compact_font: ImageFont.FreeTypeFont,
    paper_layout: PaperLayout,
    y: int,
    config: RenderConfig,
    rng: random.Random,
) -> None:
    text = line_item.text
    if not text or line_item.is_blank:
        return

    jitter = config.jitter
    widths = [measure_char(ch, font, compact_font) for ch in text]
    natural_width = sum(widths)

    left = paper_layout.left + line_item.indent
    ragged_span = (
        config.ragged_right
        if config.ragged_right > 0
        else min(20.0, 9.5 * jitter)
    )
    effective_right = float(paper_layout.right) - (
        rng.uniform(0.0, ragged_span) if line_item.justify else 0.0
    )

    if line_item.align == "right":
        start_x = max(
            float(paper_layout.left),
            float(paper_layout.right) - natural_width - rng.uniform(0.0, 4.0 * jitter),
        )
        extra = 0.0
    else:
        start_x = float(left) + rng.gauss(0.0, 0.9 * jitter)
        if line_item.justify and len(text) > 1:
            slots = sum(can_insert_gap(a, b) for a, b in zip(text, text[1:]))
            if slots > 0:
                extra = (effective_right - start_x - natural_width) / slots
                extra = max(-1.2, extra)
            else:
                extra = 0.0
        else:
            extra = rng.uniform(-0.2, 0.4) * jitter

    # Subtle wrist wave & slight line slant across the page
    wave_phase = rng.uniform(0.0, math.tau)
    wave_amp = 0.75 * jitter
    line_slant = rng.gauss(0.0, 0.0025 * jitter)

    x = start_x
    scale_cap = min(jitter, 2.2)
    pad_2x = max(24, config.font_size)

    for idx, (ch, w) in enumerate(zip(text, widths)):
        if not ch.isspace():
            is_compact = ch in COMPACT_PUNCTUATION
            base_sz = (
                max(8, round(config.font_size * compact_scale_for(ch)))
                if is_compact
                else config.font_size
            )
            in_ascii_run = is_ascii_word_char(ch)
            size_factor = 1.0 + rng.uniform(-0.04, 0.04) * (scale_cap * (0.5 if in_ascii_run else 1.0))
            sz_2x = max(12, int(round(base_sz * 2.0 * size_factor)))
            glyph_font_2x = get_cached_font(font_path_str, sz_2x)

            # Slight ink tone & pressure variation per character
            tone_shift = rng.gauss(0.0, 5.5 * jitter)
            alpha = _clamp_byte(246.0 - abs(rng.gauss(0.0, 10.0 * jitter)))
            char_fill = (
                _clamp_byte(config.ink[0] + tone_shift),
                _clamp_byte(config.ink[1] + tone_shift),
                _clamp_byte(config.ink[2] + tone_shift),
                alpha,
            )

            # Render single glyph on tight 2x RGBA stamp and apply micro-rotation
            stamp_side = sz_2x * 2 + pad_2x
            stamp = Image.new("RGBA", (stamp_side, stamp_side), (0, 0, 0, 0))
            sdraw = ImageDraw.Draw(stamp)
            origin = pad_2x // 2
            sdraw.text((origin, origin), ch, font=glyph_font_2x, fill=char_fill)

            angle_sigma = 0.85 * jitter if in_ascii_run else 1.30 * jitter
            angle = max(-4.5, min(4.5, rng.gauss(0.0, angle_sigma)))
            if abs(angle) >= 0.12:
                bbox = stamp.getbbox()
                center = (
                    ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
                    if bbox
                    else (origin + sz_2x / 2.0, origin + sz_2x / 2.0)
                )
                stamp = stamp.rotate(
                    angle,
                    resample=Image.Resampling.BICUBIC,
                    center=center,
                )

            progress = (x - left) / max(1.0, paper_layout.text_width)
            wrist_dy = wave_amp * math.sin(wave_phase + progress * math.pi * 1.6) + (
                (x - left) * line_slant
            )
            dx_sigma = 0.20 * jitter if in_ascii_run else 0.60 * jitter
            char_dx = rng.gauss(0.0, dx_sigma)
            char_dy = rng.gauss(0.0, 0.70 * jitter) + wrist_dy

            if is_compact:
                if ch in LOWER_COMPACT_PUNCTUATION:
                    ratio = 0.36
                elif ch in TALL_COMPACT_PUNCTUATION:
                    ratio = 0.12
                else:
                    ratio = 0.20
                base_y = y + config.font_size * ratio
            else:
                base_y = float(y)

            dest_x_2x = int(round((x + char_dx) * 2.0)) - origin
            dest_y_2x = int(round((base_y + char_dy) * 2.0)) - origin
            canvas_2x.alpha_composite(stamp, dest=(dest_x_2x, dest_y_2x))

        x += w
        if idx < len(text) - 1:
            if can_insert_gap(ch, text[idx + 1]):
                x += extra + rng.gauss(0.0, 0.35 * jitter)


def _draw_debug_overlay(
    image: Image.Image,
    paper_layout: PaperLayout,
    config: RenderConfig,
    ref_bottom: int,
) -> Image.Image:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    w, h = image.size

    # Draw detected horizontal rules
    for idx, ry in enumerate(paper_layout.rules):
        draw.line([(0, ry), (w, ry)], fill=(2, 132, 199, 175), width=1)
        draw.text((4, max(0, ry - 11)), f"R{idx}:{ry}", fill=(2, 100, 160, 230))

    # Draw text baseline boxes for each band
    for idx in range(paper_layout.band_count):
        band_top, band_bottom = paper_layout.rules[idx], paper_layout.rules[idx + 1]
        if config.align_mode == "rule":
            y = band_bottom - ref_bottom - config.rule_gap - config.baseline_adjust
        else:
            y = band_top + (band_bottom - band_top - ref_bottom) // 2 - config.baseline_adjust
        baseline_y = y + ref_bottom
        draw.line(
            [(paper_layout.left, baseline_y), (paper_layout.right, baseline_y)],
            fill=(22, 163, 74, 120),
            width=1,
        )

    # Draw left, indent, and right vertical guides
    draw.line([(paper_layout.left, 0), (paper_layout.left, h)], fill=(225, 29, 72, 185), width=1)
    if config.first_line_indent > 0:
        ix = paper_layout.left + config.first_line_indent
        draw.line([(ix, 0), (ix, h)], fill=(217, 119, 6, 150), width=1)
    draw.line([(paper_layout.right, 0), (paper_layout.right, h)], fill=(225, 29, 72, 185), width=1)

    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def render_page_image(
    base_paper: Image.Image,
    page_lines: list[LayoutLine],
    paper_layout: PaperLayout,
    config: RenderConfig,
    *,
    page_index: int = 0,
) -> Image.Image:
    """Render a single page of LayoutLines onto a copy of base_paper and return the PIL Image."""
    font_path_str = str(config.font_path.resolve())
    font = get_cached_font(font_path_str, config.font_size)
    compact_font = get_cached_font(font_path_str, max(8, round(config.font_size * 0.62)))
    ref_bottom = compute_reference_bottom(font)

    w, h = paper_layout.width, paper_layout.height
    if config.jitter <= 0.0:
        ink_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(ink_layer)
        for idx, line_item in enumerate(page_lines):
            band_top, band_bottom = paper_layout.rules[idx], paper_layout.rules[idx + 1]
            if config.align_mode == "rule":
                y = band_bottom - ref_bottom - config.rule_gap - config.baseline_adjust
            else:
                y = band_top + (band_bottom - band_top - ref_bottom) // 2 - config.baseline_adjust
            _draw_line_crisp(draw, line_item, font, compact_font, paper_layout, y, config)
    else:
        page_seed = (config.seed + page_index * 9973) if config.seed is not None else None
        rng = random.Random(page_seed)
        canvas_2x = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        for idx, line_item in enumerate(page_lines):
            band_top, band_bottom = paper_layout.rules[idx], paper_layout.rules[idx + 1]
            if config.align_mode == "rule":
                y = band_bottom - ref_bottom - config.rule_gap - config.baseline_adjust
            else:
                y = band_top + (band_bottom - band_top - ref_bottom) // 2 - config.baseline_adjust
            _draw_line_realistic(
                canvas_2x,
                line_item,
                font_path_str,
                font,
                compact_font,
                paper_layout,
                y,
                config,
                rng,
            )
        ink_layer = canvas_2x.resize((w, h), Image.Resampling.LANCZOS)

    result = _blend_ink_onto_paper(base_paper, ink_layer)
    if config.debug_layout:
        result = _draw_debug_overlay(result, paper_layout, config, ref_bottom)
    return result


def render_comment_images(
    text: str,
    config: RenderConfig,
    *,
    cached_paper: Image.Image | None = None,
    cached_layout: PaperLayout | None = None,
) -> tuple[list[Image.Image], PaperLayout]:
    """Render comment text into one or more PIL Images (one per page) plus resolved PaperLayout."""
    config.validate()
    paper_img = cached_paper if cached_paper is not None else Image.open(config.paper).convert("RGB")
    paper_layout = cached_layout if cached_layout is not None else resolve_paper_layout(paper_img, config)

    font_path_str = str(config.font_path.resolve())
    font = get_cached_font(font_path_str, config.font_size)
    compact_font = get_cached_font(font_path_str, max(8, round(config.font_size * 0.62)))

    all_lines = build_layout_lines(text, paper_layout, config, font, compact_font)
    pages = paginate_lines(all_lines, paper_layout.band_count, allow_pagination=config.paginate)

    rendered_pages = [
        render_page_image(paper_img, page_lines, paper_layout, config, page_index=i)
        for i, page_lines in enumerate(pages)
    ]
    return rendered_pages, paper_layout


def save_rendered_pages(images: list[Image.Image], output_path: Path) -> list[Path]:
    """Save single page to output_path, or multiple pages to output_p1.png, output_p2.png, ..."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if len(images) == 1:
        images[0].save(output_path)
        return [output_path]

    saved: list[Path] = []
    stem = output_path.stem
    suffix = output_path.suffix or ".png"
    for idx, img in enumerate(images, start=1):
        page_file = output_path.with_name(f"{stem}_p{idx}{suffix}")
        img.save(page_file)
        saved.append(page_file)
    return saved


def render_comment_to_files(text: str, output_path: Path, config: RenderConfig) -> list[Path]:
    images, _ = render_comment_images(text, config)
    return save_rendered_pages(images, output_path)
