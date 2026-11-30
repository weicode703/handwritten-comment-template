from __future__ import annotations

from functools import lru_cache
import math
from pathlib import Path
import random
from PIL import Image, ImageChops, ImageDraw, ImageFont

from .config import (
    GridGeometry,
    LayoutLine,
    PaperLayout,
    RenderConfig,
    infer_preset_grid_for_path,
)
from .detector import resolve_paper_layout
from .grid_layout import GridCellItem, build_grid_pages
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
from .photo import apply_photo_realism

REFERENCE_GLYPHS = "国永师善学AI"


@lru_cache(maxsize=64)
def get_cached_font(font_path_str: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(font_path_str, max(6, size))


def compute_reference_bottom(font: ImageFont.FreeTypeFont) -> int:
    bbox = font.getbbox(REFERENCE_GLYPHS)
    return int(bbox[3])


def compute_compact_punct_offset(
    ch: str,
    cfont: ImageFont.FreeTypeFont,
    ref_top: int,
    ref_bottom: int,
) -> tuple[float, float]:
    """Compute (dx, dy) relative to line (x, y) so CJK punctuation sits at Mainland lower-left baseline regardless of font origin."""
    pb = cfont.getbbox(ch)
    if pb is None:
        return (0.0, (ref_bottom - ref_top) * 0.35)
    px0, py0, _px1, py1 = pb
    dx = -float(px0) + max(1.5, cfont.size * 0.14)
    if ch in LOWER_COMPACT_PUNCTUATION:
        # Anchor comma/period/enumeration-comma right onto the CJK character bottom baseline
        tail = 1.5 if ch == "，" else -0.5
        dy = float(ref_bottom) - float(py1) + tail
    elif ch in TALL_COMPACT_PUNCTUATION:
        dy = float(ref_bottom) - float(py1) - 0.5
    else:
        # Colon & semicolon centered in lower-middle half of character height
        target_mid = ref_top + (ref_bottom - ref_top) * 0.62
        dy = target_mid - (py0 + py1) / 2.0
    return (dx, dy)


def _clamp_byte(val: float) -> int:
    return max(0, min(255, int(round(val))))


def _warp_glyph_stamp(stamp: Image.Image, warp_strength: float, rng: random.Random) -> Image.Image:
    """Apply subtle 3x3 elastic mesh variation so repeated characters differ organically without bending straight strokes."""
    if warp_strength <= 0.05:
        return stamp

    w, h = stamp.size
    xs = [0.0, w / 3.0, (2.0 * w) / 3.0, float(w)]
    ys = [0.0, h / 3.0, (2.0 * h) / 3.0, float(h)]

    eff = min(warp_strength, 1.8)
    # Keep shear & aspect subtle so strokes stay crisp and structurally sound, never rubbery
    shear_x = rng.gauss(0.0, 0.016 * eff)
    aspect_x = 1.0 + rng.uniform(-0.024, 0.024) * eff
    aspect_y = 1.0 + rng.uniform(-0.020, 0.020) * eff
    max_disp = min(w, h) * 0.028 * eff
    sigma = min(w, h) * 0.013 * eff

    cx, cy = w / 2.0, h / 2.0
    src_grid: list[list[tuple[float, float]]] = []
    for r in range(4):
        row_pts: list[tuple[float, float]] = []
        for c in range(4):
            bx, by = xs[c], ys[r]
            if 0 < r < 3 and 0 < c < 3:
                dx = max(-max_disp, min(max_disp, rng.gauss(0.0, sigma)))
                dy = max(-max_disp, min(max_disp, rng.gauss(0.0, sigma)))
                sx = cx + (bx - cx) * aspect_x + (by - cy) * shear_x + dx
                sy = cy + (by - cy) * aspect_y + dy
                row_pts.append((sx, sy))
            else:
                row_pts.append((bx, by))
        src_grid.append(row_pts)

    mesh_data = []
    for r in range(3):
        for c in range(3):
            dst_box = (int(round(xs[c])), int(round(ys[r])), int(round(xs[c + 1])), int(round(ys[r + 1])))
            nw = src_grid[r][c]
            sw = src_grid[r + 1][c]
            se = src_grid[r + 1][c + 1]
            ne = src_grid[r][c + 1]
            src_quad = (nw[0], nw[1], sw[0], sw[1], se[0], se[1], ne[0], ne[1])
            mesh_data.append((dst_box, src_quad))

    return stamp.transform((w, h), Image.Transform.MESH, mesh_data, resample=Image.Resampling.BICUBIC)


def _blend_ink_onto_paper(paper_rgb: Image.Image, ink_rgba: Image.Image) -> Image.Image:
    """Composite RGBA ink onto paper with subtle multiply blending so paper lines/grain show naturally."""
    base_rgba = paper_rgb.convert("RGBA")
    ink_rgb_on_white = Image.new("RGB", paper_rgb.size, (255, 255, 255))
    ink_rgb_on_white.paste(ink_rgba.convert("RGB"), mask=ink_rgba.getchannel("A"))
    multiplied = ImageChops.multiply(paper_rgb, ink_rgb_on_white)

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
            extra = max(-1.2, extra)
        else:
            extra = 0.0

    rgba_fill = (*config.ink, 250)
    x = start_x
    font_path_str = str(config.font_path.resolve())
    ref_bbox = font.getbbox(REFERENCE_GLYPHS)
    ref_top, ref_bottom = int(ref_bbox[1]), int(ref_bbox[3])
    for idx, (ch, w) in enumerate(zip(text, widths)):
        if ch in COMPACT_PUNCTUATION:
            cfont = get_cached_font(font_path_str, max(8, round(config.font_size * compact_scale_for(ch))))
            pdx, pdy = compute_compact_punct_offset(ch, cfont, ref_top, ref_bottom)
            draw.text((round(x + pdx), round(y + pdy)), ch, font=cfont, fill=rgba_fill)
        else:
            draw.text((round(x), y), ch, font=font, fill=rgba_fill)
        x += w
        if idx < len(text) - 1 and extra != 0.0 and can_insert_gap(ch, text[idx + 1]):
            x += extra


def _stamp_single_glyph_2x(
    canvas_2x: Image.Image,
    ch: str,
    dest_x: float,
    dest_y: float,
    font_path_str: str,
    base_size: int,
    config: RenderConfig,
    rng: random.Random,
    *,
    is_ascii: bool = False,
    enable_warp: bool = True,
    angle_override: float | None = None,
) -> None:
    jitter = config.jitter
    warp_amt = (
        config.effective_stroke_warp
        if (enable_warp and not is_ascii)
        else (config.effective_stroke_warp * 0.25 if enable_warp else 0.0)
    )
    scale_cap = min(max(jitter, 0.20), 1.8)
    size_factor = (
        1.0 + rng.uniform(-0.022, 0.022) * (scale_cap * (0.45 if is_ascii else 1.0))
        if jitter > 0
        else 1.0
    )
    sz_2x = max(12, int(round(base_size * 2.0 * size_factor)))
    glyph_font_2x = get_cached_font(font_path_str, sz_2x)

    tone_shift = rng.gauss(0.0, 4.0 * jitter) if jitter > 0 else 0.0
    alpha = _clamp_byte(248.0 - abs(rng.gauss(0.0, 7.5 * jitter))) if jitter > 0 else 250
    char_fill = (
        _clamp_byte(config.ink[0] + tone_shift),
        _clamp_byte(config.ink[1] + tone_shift),
        _clamp_byte(config.ink[2] + tone_shift),
        alpha,
    )

    pad_2x = max(28, base_size + 6)
    stamp_side = sz_2x * 2 + pad_2x
    stamp = Image.new("RGBA", (stamp_side, stamp_side), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(stamp)
    origin = pad_2x // 2
    sdraw.text((origin, origin), ch, font=glyph_font_2x, fill=char_fill)

    if warp_amt > 0.05:
        stamp = _warp_glyph_stamp(stamp, warp_amt, rng)

    if jitter > 0.02:
        if angle_override is not None:
            angle = angle_override
        else:
            angle_sigma = 0.35 * jitter if is_ascii else 0.55 * jitter
            angle = max(-2.0, min(2.0, rng.gauss(0.0, angle_sigma)))
        if abs(angle) >= 0.10:
            bbox = stamp.getbbox()
            center = (
                ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
                if bbox
                else (origin + sz_2x / 2.0, origin + sz_2x / 2.0)
            )
            stamp = stamp.rotate(angle, resample=Image.Resampling.BICUBIC, center=center)

    dx_2x = int(round(dest_x * 2.0)) - origin
    dy_2x = int(round(dest_y * 2.0)) - origin
    canvas_2x.alpha_composite(stamp, dest=(dx_2x, dy_2x))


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
                extra = max(-1.2, (effective_right - start_x - natural_width) / slots)
            else:
                extra = 0.0
        else:
            extra = rng.uniform(-0.2, 0.4) * jitter

    wave_phase = rng.uniform(0.0, math.tau)
    wave_amp = 0.50 * jitter
    line_slant = rng.gauss(0.0, 0.0016 * jitter)
    # Consistent writer hand-posture lean across the line (prevents drunken opposite-tilting neighbors)
    posture_lean = rng.uniform(-0.75, 0.55) * min(jitter, 1.3)
    corr_dy = 0.0
    corr_angle = posture_lean

    ref_bbox = font.getbbox(REFERENCE_GLYPHS)
    ref_top, ref_bottom = int(ref_bbox[1]), int(ref_bbox[3])
    x = start_x
    for idx, (ch, w) in enumerate(zip(text, widths)):
        if not ch.isspace():
            is_compact = ch in COMPACT_PUNCTUATION
            base_sz = (
                max(8, round(config.font_size * compact_scale_for(ch)))
                if is_compact
                else config.font_size
            )
            in_ascii_run = is_ascii_word_char(ch)

            progress = (x - left) / max(1.0, paper_layout.text_width)
            wrist_dy = wave_amp * math.sin(wave_phase + progress * math.pi * 1.4) + (
                (x - left) * line_slant
            )
            corr_dy = 0.55 * corr_dy + rng.gauss(0.0, 0.28 * jitter)
            corr_angle = 0.55 * corr_angle + 0.45 * posture_lean + rng.gauss(0.0, 0.42 * jitter)
            clamped_angle = max(-2.0, min(2.0, corr_angle * (0.5 if in_ascii_run else 1.0)))

            dx_sigma = 0.12 * jitter if in_ascii_run else 0.24 * jitter
            char_dx = rng.gauss(0.0, dx_sigma)
            char_dy = corr_dy + wrist_dy

            if is_compact:
                cfont = get_cached_font(font_path_str, base_sz)
                pdx, pdy = compute_compact_punct_offset(ch, cfont, ref_top, ref_bottom)
                draw_x = x + pdx + char_dx * 0.5
                draw_y = y + pdy + char_dy * 0.5
            else:
                draw_x = x + char_dx
                draw_y = float(y) + char_dy

            _stamp_single_glyph_2x(
                canvas_2x,
                ch,
                draw_x,
                draw_y,
                font_path_str,
                base_sz,
                config,
                rng,
                is_ascii=in_ascii_run,
                enable_warp=not is_compact,
                angle_override=clamped_angle,
            )

        x += w
        if idx < len(text) - 1 and can_insert_gap(ch, text[idx + 1]):
            x += extra + rng.gauss(0.0, 0.16 * jitter)


def _render_grid_page(
    base_paper: Image.Image,
    cells: list[GridCellItem],
    grid: GridGeometry,
    config: RenderConfig,
    *,
    page_index: int = 0,
) -> Image.Image:
    """Render squared manuscript paper (方格原稿纸) cells with centered CJK / paired ASCII + hanging punct."""
    w, h = base_paper.size
    font_path_str = str(config.font_path.resolve())
    # Clamp font size gracefully so glyphs sit comfortably inside cell_w x cell_h (~80% of cell)
    cell_font_sz = min(config.font_size, int(round(min(grid.cell_w, grid.cell_h) * 0.82)))
    font = get_cached_font(font_path_str, cell_font_sz)
    ref_bbox = font.getbbox(REFERENCE_GLYPHS)
    glyph_h = ref_bbox[3] - ref_bbox[1]
    top_offset = ref_bbox[1]

    page_seed = (config.seed + page_index * 9973) if config.seed is not None else None
    rng = random.Random(page_seed)
    jitter = config.jitter

    canvas_2x = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    pitch = grid.row_pitch

    for cell in cells:
        cx0 = grid.x0 + cell.col * grid.cell_w
        cy0 = grid.y0 + cell.row * pitch
        txt = cell.text

        if len(txt) == 1 and txt in COMPACT_PUNCTUATION:
            p_sz = max(9, round(cell_font_sz * compact_scale_for(txt)))
            cfont = get_cached_font(font_path_str, p_sz)
            pdx, pdy = compute_compact_punct_offset(txt, cfont, top_offset, int(ref_bbox[3]))
            base_cell_y = cy0 + (grid.cell_h - glyph_h) / 2.0 - top_offset - config.baseline_adjust
            px = cx0 + 3.0 + pdx + rng.gauss(0.0, 0.35 * jitter)
            py = base_cell_y + pdy + rng.gauss(0.0, 0.35 * jitter)
            _stamp_single_glyph_2x(
                canvas_2x, txt, px, py, font_path_str, p_sz, config, rng, enable_warp=False
            )
        elif len(txt) == 2 and all(ch.isascii() for ch in txt):
            # Render 2 half-width ASCII characters side-by-side inside 1 square cell
            ascii_sz = max(10, round(cell_font_sz * 0.86))
            afont = get_cached_font(font_path_str, ascii_sz)
            w0 = afont.getlength(txt[0])
            w1 = afont.getlength(txt[1])
            pair_w = w0 + w1
            ax = cx0 + (grid.cell_w - pair_w) / 2.0 + rng.gauss(0.0, 0.35 * jitter)
            ay = cy0 + (grid.cell_h - glyph_h) / 2.0 - top_offset - config.baseline_adjust + 1 + rng.gauss(0.0, 0.45 * jitter)
            _stamp_single_glyph_2x(canvas_2x, txt[0], ax, ay, font_path_str, ascii_sz, config, rng, is_ascii=True)
            _stamp_single_glyph_2x(canvas_2x, txt[1], ax + w0, ay, font_path_str, ascii_sz, config, rng, is_ascii=True)
        else:
            cw = font.getlength(txt)
            gx = cx0 + (grid.cell_w - cw) / 2.0 + rng.gauss(0.0, 0.55 * jitter)
            gy = cy0 + (grid.cell_h - glyph_h) / 2.0 - top_offset - config.baseline_adjust + rng.gauss(0.0, 0.60 * jitter)
            _stamp_single_glyph_2x(
                canvas_2x,
                txt,
                gx,
                gy,
                font_path_str,
                cell_font_sz,
                config,
                rng,
                is_ascii=txt.isascii(),
            )

        if cell.hanging_punct:
            hp_x = cx0 + grid.cell_w - 2.0
            for hp_ch in cell.hanging_punct:
                hp_sz = max(9, round(cell_font_sz * 0.62))
                hp_y = cy0 + grid.cell_h * (0.48 if hp_ch in LOWER_COMPACT_PUNCTUATION else 0.22)
                _stamp_single_glyph_2x(
                    canvas_2x, hp_ch, hp_x, hp_y, font_path_str, hp_sz, config, rng, enable_warp=False
                )
                hp_x += hp_sz * 0.55

    ink_layer = canvas_2x.resize((w, h), Image.Resampling.LANCZOS)
    result = _blend_ink_onto_paper(base_paper, ink_layer)

    if config.debug_layout:
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(ov)
        odraw.rectangle(
            [
                (grid.x0, grid.y0),
                (grid.x0 + grid.cols * grid.cell_w, grid.y0 + grid.rows * pitch - grid.row_gap),
            ],
            outline=(225, 29, 72, 200),
            width=2,
        )
        result = Image.alpha_composite(result.convert("RGBA"), ov).convert("RGB")

    if config.photo_scene != "none":
        photo_seed = (config.seed or 42) + page_index * 31
        result = apply_photo_realism(
            result,
            scene=config.photo_scene,
            strength=config.photo_strength,
            seed=photo_seed,
        )
    return result


def _draw_debug_overlay(
    image: Image.Image,
    paper_layout: PaperLayout,
    config: RenderConfig,
    ref_bottom: int,
) -> Image.Image:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    w, h = image.size

    for idx, ry in enumerate(paper_layout.rules):
        draw.line([(0, ry), (w, ry)], fill=(2, 132, 199, 175), width=1)
        draw.text((4, max(0, ry - 11)), f"R{idx}:{ry}", fill=(2, 100, 160, 230))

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
    if paper_layout.grid is not None and not page_lines:
        return _render_grid_page(base_paper, [], paper_layout.grid, config, page_index=page_index)

    font_path_str = str(config.font_path.resolve())
    font = get_cached_font(font_path_str, config.font_size)
    compact_font = get_cached_font(font_path_str, max(8, round(config.font_size * 0.62)))
    ref_bottom = compute_reference_bottom(font)

    w, h = paper_layout.width, paper_layout.height
    use_supersampled = config.jitter > 0.0 or config.effective_stroke_warp > 0.0

    if not use_supersampled:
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

    if config.photo_scene != "none":
        photo_seed = (config.seed or 42) + page_index * 31
        result = apply_photo_realism(
            result,
            scene=config.photo_scene,
            strength=config.photo_strength,
            seed=photo_seed,
        )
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

    effective_grid = config.grid or infer_preset_grid_for_path(config.paper)
    if effective_grid is not None:
        w, h = paper_img.size
        grid_layout = PaperLayout(
            width=w,
            height=h,
            rules=[],
            left=effective_grid.x0,
            right=effective_grid.x0 + effective_grid.cols * effective_grid.cell_w,
            auto_detected=False,
            grid=effective_grid,
        )
        grid_pages = build_grid_pages(text, effective_grid, config)
        rendered_pages = [
            _render_grid_page(paper_img, cells, effective_grid, config, page_index=i)
            for i, cells in enumerate(grid_pages)
        ]
        return rendered_pages, grid_layout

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
