from __future__ import annotations

from pathlib import Path
import random
from PIL import Image, ImageDraw

PAPERS_DIR = Path(__file__).resolve().parent.parent / "assets" / "papers"


def _make_textured_base(
    width: int,
    height: int,
    base_rgb: tuple[int, int, int],
    grain_sigma: float = 2.2,
    seed: int = 2026,
) -> Image.Image:
    """Create a subtle, realistic paper-fiber textured RGB image."""
    rng = random.Random(seed)
    img = Image.new("RGB", (width, height), base_rgb)
    px = img.load()
    r0, g0, b0 = base_rgb
    for y in range(height):
        row_bias = rng.gauss(0.0, grain_sigma * 0.35)
        for x in range(width):
            n = rng.gauss(row_bias, grain_sigma)
            r = max(0, min(255, int(round(r0 + n))))
            g = max(0, min(255, int(round(g0 + n * 0.96))))
            b = max(0, min(255, int(round(b0 + n * 0.90))))
            px[x, y] = (r, g, b)
    return img


def generate_warm_ivory(out_path: Path) -> None:
    """米黄道林信笺：象牙暖底 + 顶部古典文武双线 + 暖褐细横线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (250, 245, 232), grain_sigma=2.0, seed=101)
    draw = ImageDraw.Draw(img)

    draw.line([(32, 39), (w - 32, 39)], fill=(176, 148, 108), width=2)
    draw.line([(32, 44), (w - 32, 44)], fill=(196, 172, 136), width=1)

    for i in range(1, 10):
        y = 44 + i * 68
        draw.line([(32, y), (w - 32, y)], fill=(208, 191, 162), width=1)

    draw.line([(32, 44 + 9 * 68 + 4), (w - 32, 44 + 9 * 68 + 4)], fill=(184, 158, 120), width=2)
    img.save(out_path)


def generate_red_academy(out_path: Path) -> None:
    """书院朱栏评语笺：宣纸白底 + 朱砂红文武眉栏 + 雅致绛灰横线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (253, 250, 245), grain_sigma=1.6, seed=202)
    draw = ImageDraw.Draw(img)

    crimson = (184, 59, 43)
    crimson_light = (214, 168, 160)

    draw.line([(30, 38), (w - 30, 38)], fill=crimson, width=2)
    draw.line([(30, 43), (w - 30, 43)], fill=crimson, width=1)

    for i in range(1, 10):
        y = 43 + i * 68
        color = crimson if i == 9 else crimson_light
        draw.line([(30, y), (w - 30, y)], fill=color, width=1)

    draw.line([(30, 43 + 9 * 68 + 4), (w - 30, 43 + 9 * 68 + 4)], fill=crimson, width=2)
    img.save(out_path)


def generate_campus_note(out_path: Path) -> None:
    """学院双红线笔记页：清透白底 + 天青蓝横线 + 左侧经典双竖红线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (251, 252, 250), grain_sigma=1.4, seed=303)
    draw = ImageDraw.Draw(img)

    draw.line([(20, 50), (w - 20, 50)], fill=(138, 168, 198), width=2)
    draw.line([(20, 54), (w - 20, 54)], fill=(165, 190, 214), width=1)

    for i in range(1, 10):
        y = 54 + i * 66
        draw.line([(20, y), (w - 20, y)], fill=(176, 200, 222), width=1)

    margin_red = (224, 132, 132)
    draw.line([(62, 0), (62, h)], fill=margin_red, width=1)
    draw.line([(66, 0), (66, h)], fill=margin_red, width=1)
    img.save(out_path)


def generate_bamboo_green(out_path: Path) -> None:
    """竹青护眼手账笺：柔和浅豆绿护眼纸底 + 四角古典折角纹 + 松绿横线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (239, 245, 237), grain_sigma=1.8, seed=404)
    draw = ImageDraw.Draw(img)

    corner_col = (146, 174, 144)
    top_bot_col = (142, 172, 140)
    line_col = (168, 194, 166)

    m, arm = 18, 22
    for cx, cy, dx, dy in (
        (m, m, 1, 1),
        (w - 1 - m, m, -1, 1),
        (m, h - 1 - m, 1, -1),
        (w - 1 - m, h - 1 - m, -1, -1),
    ):
        draw.line([(cx, cy), (cx + dx * arm, cy)], fill=corner_col, width=2)
        draw.line([(cx, cy), (cx, cy + dy * arm)], fill=corner_col, width=2)

    for i in range(10):
        y = 44 + i * 66
        col = top_bot_col if i in (0, 9) else line_col
        draw.line([(36, y), (w - 36, y)], fill=col, width=2 if i == 0 else 1)

    img.save(out_path)


def generate_kraft_vintage(out_path: Path) -> None:
    """复古浅牛皮书笺：温暖浅牛皮纸颗粒肌理 + 胡桃木棕横线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (238, 225, 202), grain_sigma=3.4, seed=505)
    draw = ImageDraw.Draw(img)

    top_col = (146, 120, 88)
    rule_col = (178, 154, 122)

    draw.line([(32, 40), (w - 32, 40)], fill=top_col, width=2)
    for i in range(1, 10):
        y = 40 + i * 68
        draw.line([(32, y), (w - 32, y)], fill=top_col if i == 9 else rule_col, width=1)

    img.save(out_path)


def _draw_manuscript_grid(
    img: Image.Image,
    *,
    frame_rgb: tuple[int, int, int],
    cell_rgb: tuple[int, int, int],
    cols: int = 18,
    rows: int = 13,
    x0: int = 46,
    y0: int = 52,
    cell_w: int = 28,
    cell_h: int = 28,
    row_gap: int = 15,
) -> None:
    """Draw authentic Chinese squared manuscript paper (原稿纸) with double outer frame."""
    draw = ImageDraw.Draw(img)
    total_w = cols * cell_w
    pitch = cell_h + row_gap
    total_h = rows * cell_h + (rows - 1) * row_gap
    x1 = x0 + total_w
    y1 = y0 + total_h

    # Traditional double outer border around the manuscript block
    draw.rectangle([(x0 - 5, y0 - 5), (x1 + 5, y1 + 5)], outline=frame_rgb, width=2)
    draw.rectangle([(x0, y0), (x1, y1)], outline=frame_rgb, width=1)

    for r in range(rows):
        ry0 = y0 + r * pitch
        ry1 = ry0 + cell_h
        # Horizontal top & bottom borders of this row of squares
        draw.line([(x0, ry0), (x1, ry0)], fill=cell_rgb, width=1)
        draw.line([(x0, ry1), (x1, ry1)], fill=cell_rgb, width=1)
        # Vertical cell dividers within this row (leaving row_gap aisle clean!)
        for c in range(1, cols):
            cx = x0 + c * cell_w
            draw.line([(cx, ry0), (cx, ry1)], fill=cell_rgb, width=1)

        # Subtle center tick mark in the middle aisle (row 6) like traditional 稿纸
        if r == rows // 2 - 1:
            mid_x = (x0 + x1) // 2
            mid_y = ry1 + row_gap // 2
            draw.line([(mid_x - 10, mid_y), (mid_x + 10, mid_y)], fill=frame_rgb, width=1)


def generate_grid_green(out_path: Path) -> None:
    """经典绿格原稿纸 (18×13 = 234格)。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (249, 251, 246), grain_sigma=1.6, seed=606)
    _draw_manuscript_grid(
        img,
        frame_rgb=(82, 148, 104),
        cell_rgb=(142, 192, 156),
    )
    img.save(out_path)


def generate_grid_red(out_path: Path) -> None:
    """朱丝栏红格作文笺 (18×13 = 234格)。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (252, 248, 238), grain_sigma=1.9, seed=707)
    _draw_manuscript_grid(
        img,
        frame_rgb=(192, 84, 68),
        cell_rgb=(224, 152, 140),
    )
    img.save(out_path)


def main() -> None:
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    generate_warm_ivory(PAPERS_DIR / "warm-ivory.png")
    generate_red_academy(PAPERS_DIR / "red-academy.png")
    generate_campus_note(PAPERS_DIR / "campus-note.png")
    generate_bamboo_green(PAPERS_DIR / "bamboo-green.png")
    generate_kraft_vintage(PAPERS_DIR / "kraft-vintage.png")
    generate_grid_green(PAPERS_DIR / "grid-green.png")
    generate_grid_red(PAPERS_DIR / "grid-red.png")
    print(f"Generated 7 stationery & manuscript templates in {PAPERS_DIR}")


if __name__ == "__main__":
    main()
