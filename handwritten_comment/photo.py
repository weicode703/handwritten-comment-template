from __future__ import annotations

import math
import random
from typing import Literal
from PIL import Image, ImageChops, ImageDraw, ImageFilter

PhotoScene = Literal["none", "sunlit", "wood", "linen"]


def _solve_perspective_coeffs(
    src_pts: list[tuple[float, float]],
    dst_pts: list[tuple[float, float]],
) -> list[float]:
    """Compute 8 perspective transform coefficients mapping output dst_pts back to input src_pts."""
    # PIL Image.Transform.PERSPECTIVE maps output (x, y) -> input (X, Y):
    # X = (a*x + b*y + c) / (g*x + h*y + 1)
    # Y = (d*x + e*y + f) / (g*x + h*y + 1)
    matrix: list[list[float]] = []
    rhs: list[float] = []
    for (X, Y), (x, y) in zip(src_pts, dst_pts):
        matrix.append([x, y, 1.0, 0.0, 0.0, 0.0, -X * x, -X * y])
        rhs.append(X)
        matrix.append([0.0, 0.0, 0.0, x, y, 1.0, -Y * x, -Y * y])
        rhs.append(Y)

    # Gauss-Jordan elimination on 8x8 system
    n = 8
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(matrix[r][col]))
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        rhs[col], rhs[pivot] = rhs[pivot], rhs[col]

        div = matrix[col][col]
        if abs(div) < 1e-12:
            return [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]
        for j in range(col, n):
            matrix[col][j] /= div
        rhs[col] /= div

        for r in range(n):
            if r != col and abs(matrix[r][col]) > 1e-12:
                factor = matrix[r][col]
                for j in range(col, n):
                    matrix[r][j] -= factor * matrix[col][j]
                rhs[r] -= factor * rhs[col]

    return rhs


def _make_desk_surface(width: int, height: int, scene: PhotoScene, rng: random.Random) -> Image.Image:
    """Synthesize a realistic tactile desk background (wood grain, linen mat, or sunlit table)."""
    if scene == "wood":
        # Generate low-res directional wood-fiber streaks and upscale smoothly
        lw, lh = max(64, width // 6), max(32, height // 18)
        grain = Image.new("RGB", (lw, lh))
        gpx = grain.load()
        base_r, base_g, base_b = 148, 112, 80
        for y in range(lh):
            plank_tone = rng.gauss(0.0, 6.5) + 5.0 * math.sin(y * 0.55)
            for x in range(lw):
                wave = 7.5 * math.sin(x * 0.14 + math.sin(y * 0.35) * 2.2) + rng.gauss(0.0, 4.0)
                d = plank_tone + wave
                gpx[x, y] = (
                    max(0, min(255, int(round(base_r + d)))),
                    max(0, min(255, int(round(base_g + d * 0.82)))),
                    max(0, min(255, int(round(base_b + d * 0.64)))),
                )
        desk = grain.resize((width, height), Image.Resampling.BICUBIC)
        return desk

    if scene == "linen":
        # Woven warm-gray architectural desk mat
        lw, lh = max(120, width // 2), max(120, height // 2)
        mat = Image.new("RGB", (lw, lh))
        mpx = mat.load()
        for y in range(lh):
            wy = 2.2 if (y % 2 == 0) else -2.2
            for x in range(lw):
                wx = 2.2 if (x % 2 == 0) else -2.2
                n = rng.gauss(0.0, 2.8) + (wx + wy) * 0.65
                mpx[x, y] = (
                    max(0, min(255, int(round(208 + n)))),
                    max(0, min(255, int(round(204 + n)))),
                    max(0, min(255, int(round(197 + n)))),
                )
        return mat.resize((width, height), Image.Resampling.BILINEAR)

    # Default 'sunlit': warm matte ivory-stone tabletop
    lw, lh = max(96, width // 4), max(96, height // 4)
    stone = Image.new("RGB", (lw, lh))
    spx = stone.load()
    for y in range(lh):
        for x in range(lw):
            n = rng.gauss(0.0, 2.2)
            spx[x, y] = (
                max(0, min(255, int(round(230 + n)))),
                max(0, min(255, int(round(224 + n * 0.95)))),
                max(0, min(255, int(round(214 + n * 0.90)))),
            )
    return stone.resize((width, height), Image.Resampling.BICUBIC)


def _apply_paper_wave_shading(paper: Image.Image, strength: float, rng: random.Random) -> Image.Image:
    """Simulate subtle non-flat paper curvature shading before perspective projection."""
    w, h = paper.size
    gw, gh = 48, 56
    shade = Image.new("RGB", (gw, gh))
    px = shade.load()
    phase_x = rng.uniform(0.0, math.tau)
    phase_y = rng.uniform(0.0, math.tau)
    amp = 5.5 * strength
    for y in range(gh):
        ny = y / max(1, gh - 1)
        for x in range(gw):
            nx = x / max(1, gw - 1)
            # Gentle diagonal bulge + slight edge curl
            curl = math.sin(nx * math.pi * 1.3 + phase_x) * math.cos(ny * math.pi * 1.1 + phase_y)
            val = int(round(251.0 + amp * curl))
            c = max(230, min(255, val))
            px[x, y] = (c, c, max(228, c - 1))
    shade_full = shade.resize((w, h), Image.Resampling.BICUBIC)
    return ImageChops.multiply(paper, shade_full)


def _build_scene_lighting_map(
    width: int,
    height: int,
    scene: PhotoScene,
    strength: float,
    rng: random.Random,
) -> Image.Image:
    """Build a continuous scene-wide lighting & window-shadow map shared across desk and paper."""
    gw, gh = 96, 110
    light = Image.new("RGB", (gw, gh))
    px = light.load()

    # Directional natural window light from upper-left to lower-right
    falloff = 0.13 * min(strength, 1.6)
    beam_angle = rng.uniform(0.52, 0.72)
    cos_a, sin_a = math.cos(beam_angle), math.sin(beam_angle)
    beam_offset = rng.uniform(0.0, 4.0)

    for y in range(gh):
        ny = y / max(1, gh - 1)
        for x in range(gw):
            nx = x / max(1, gw - 1)
            dist = nx * 0.62 + ny * 0.58
            lum = 1.03 - falloff * dist

            # Corner vignette
            cx, cy = nx - 0.5, ny - 0.5
            r2 = cx * cx + cy * cy
            lum -= 0.07 * strength * r2

            if scene == "sunlit":
                # Soft diagonal window-frame / foliage dappled light bands
                proj = (nx * cos_a + ny * sin_a) * 9.5 + beam_offset
                blind = 0.5 + 0.5 * math.sin(proj)
                leaf = 0.5 + 0.5 * math.cos((nx * 5.2 - ny * 4.1) + beam_offset * 0.7)
                dapple = (blind * 0.72 + leaf * 0.28)
                lum *= (0.90 + 0.13 * dapple * min(strength, 1.4))
                # Warm golden sunlight tint in lit regions, slightly cooler in shadow
                r = max(0, min(255, int(round(255 * lum * 1.01))))
                g = max(0, min(255, int(round(255 * lum * 0.995))))
                b = max(0, min(255, int(round(255 * lum * (0.965 if dapple > 0.5 else 0.985)))))
            else:
                r = max(0, min(255, int(round(255 * lum))))
                g = max(0, min(255, int(round(255 * lum * 0.995))))
                b = max(0, min(255, int(round(255 * lum * 0.985))))
            px[x, y] = (r, g, b)

    blurred = light.filter(ImageFilter.GaussianBlur(radius=3.2))
    return blurred.resize((width, height), Image.Resampling.BICUBIC)


def _add_sensor_grain(image: Image.Image, strength: float, rng: random.Random) -> Image.Image:
    """Add subtle smartphone camera CMOS luminance micro-grain."""
    if strength <= 0.05:
        return image
    w, h = image.size
    # Tile a 128x128 zero-mean grain patch for speed (<2ms on full HD)
    tile_sz = 128
    grain_tile = Image.new("L", (tile_sz, tile_sz))
    tpx = grain_tile.load()
    sigma = 2.2 * min(strength, 1.6)
    for y in range(tile_sz):
        for x in range(tile_sz):
            tpx[x, y] = max(0, min(255, int(round(128.0 + rng.gauss(0.0, sigma)))))

    grain_layer = Image.new("L", (w, h))
    for ty in range(0, h, tile_sz):
        for tx in range(0, w, tile_sz):
            grain_layer.paste(grain_tile, (tx, ty))

    grain_rgb = Image.merge("RGB", (grain_layer, grain_layer, grain_layer))
    # Soft grain blend around midpoint 128: out = clamp(img + (grain - 128))
    darker = ImageChops.subtract(image, ImageChops.subtract(Image.new("RGB", (w, h), (128, 128, 128)), grain_rgb))
    lighter = ImageChops.add(darker, ImageChops.subtract(grain_rgb, Image.new("RGB", (w, h), (128, 128, 128))))
    return lighter


def apply_photo_realism(
    page_img: Image.Image,
    *,
    scene: PhotoScene = "sunlit",
    strength: float = 1.0,
    seed: int = 42,
) -> Image.Image:
    """Transform a flat rendered page into a realistic overhead smartphone photograph on a desk."""
    if scene == "none" or strength <= 0.0:
        return page_img

    rng = random.Random(seed)
    pw, ph = page_img.size

    # Pad canvas so realistic desk surface & paper drop-shadow frame the sheet
    pad_x = int(round(pw * 0.075))
    pad_y = int(round(ph * 0.068))
    cw, ch = pw + pad_x * 2, ph + pad_y * 2

    desk = _make_desk_surface(cw, ch, scene, rng)
    curved_paper = _apply_paper_wave_shading(page_img, strength, rng)

    # Source corners of the flat paper image
    src_pts = [(0.0, 0.0), (float(pw), 0.0), (float(pw), float(ph)), (0.0, float(ph))]

    # Destination quadrilateral on the desk: subtle overhead camera keystone + slight casual rotation
    angle = rng.uniform(-0.020, 0.020) * min(strength, 1.5)
    cos_t, sin_t = math.cos(angle), math.sin(angle)
    cx, cy = cw / 2.0, ch / 2.0

    # Overhead camera slightly closer to bottom edge -> top edge narrows by ~1.5%..2.8%
    keystone = pw * 0.018 * min(strength, 1.5)
    base_corners = [
        (-pw / 2.0 + keystone + rng.uniform(-2.0, 2.0), -ph / 2.0 + keystone * 0.4),
        (pw / 2.0 - keystone + rng.uniform(-2.0, 2.0), -ph / 2.0 + keystone * 0.3),
        (pw / 2.0 + keystone * 0.45 + rng.uniform(-2.0, 2.0), ph / 2.0 - keystone * 0.2),
        (-pw / 2.0 - keystone * 0.45 + rng.uniform(-2.0, 2.0), ph / 2.0 - keystone * 0.2),
    ]
    dst_pts = [
        (cx + x * cos_t - y * sin_t, cy + x * sin_t + y * cos_t)
        for x, y in base_corners
    ]

    coeffs = _solve_perspective_coeffs(src_pts, dst_pts)

    # Warp paper with paper-colored out-of-bounds fill so BICUBIC never samples black at edges
    edge_rgb = curved_paper.getpixel((min(2, pw - 1), min(2, ph - 1)))
    warped_paper = curved_paper.transform(
        (cw, ch),
        Image.Transform.PERSPECTIVE,
        coeffs,
        resample=Image.Resampling.BICUBIC,
        fillcolor=edge_rgb,
    )
    mask_2x = Image.new("L", (cw * 2, ch * 2), 0)
    mdraw = ImageDraw.Draw(mask_2x)
    mdraw.polygon([(x * 2.0, y * 2.0) for x, y in dst_pts], fill=255)
    paper_mask = mask_2x.resize((cw, ch), Image.Resampling.LANCZOS)

    # Dual-layer realistic shadow: tight contact shadow + soft ambient lifted-paper shadow
    ambient_shadow_mask = paper_mask.filter(ImageFilter.GaussianBlur(radius=11.0 * min(strength, 1.4)))
    contact_shadow_mask = paper_mask.filter(ImageFilter.GaussianBlur(radius=2.2))

    comp = desk.convert("RGBA")

    # Ambient shadow shifted towards bottom-right away from upper-left window light
    amb_layer = Image.new("RGBA", (cw, ch), (18, 15, 12, 0))
    amb_alpha = ambient_shadow_mask.point(lambda p: int(p * 0.30 * min(strength, 1.3)))
    amb_shifted = Image.new("L", (cw, ch), 0)
    amb_shifted.paste(amb_alpha, (int(round(6 * strength)), int(round(9 * strength))))
    amb_layer.putalpha(amb_shifted)
    comp = Image.alpha_composite(comp, amb_layer)

    # Tight contact shadow right beneath paper edge
    cnt_layer = Image.new("RGBA", (cw, ch), (15, 12, 10, 0))
    cnt_alpha = contact_shadow_mask.point(lambda p: int(p * 0.34))
    cnt_shifted = Image.new("L", (cw, ch), 0)
    cnt_shifted.paste(cnt_alpha, (2, 3))
    cnt_layer.putalpha(cnt_shifted)
    comp = Image.alpha_composite(comp, cnt_layer)

    # Paste perspective-warped paper onto shadowed desk
    paper_rgba = warped_paper.convert("RGBA")
    paper_rgba.putalpha(paper_mask)
    scene_rgb = Image.alpha_composite(comp, paper_rgba).convert("RGB")

    # Apply unified natural window illumination & dappled shadow across both desk and paper
    lighting_map = _build_scene_lighting_map(cw, ch, scene, strength, rng)
    lit_scene = ImageChops.multiply(scene_rgb, lighting_map)

    # Subtle optical edge lens softness (keep center 100% sharp)
    soft_edges = lit_scene.filter(ImageFilter.GaussianBlur(radius=0.55))
    focus_mask = Image.new("L", (cw, ch), 0)
    fdraw = ImageDraw.Draw(focus_mask)
    fdraw.ellipse([int(cw * 0.08), int(ch * 0.08), int(cw * 0.92), int(ch * 0.92)], fill=255)
    focus_mask = focus_mask.filter(ImageFilter.GaussianBlur(radius=max(16, cw // 8)))
    focused = Image.composite(lit_scene, soft_edges, focus_mask)

    return _add_sensor_grain(focused, strength, rng)
