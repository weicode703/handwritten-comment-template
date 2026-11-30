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
    # Generate low+high frequency paper grain smoothly using 2x + 1x blend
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

    # Top double header rule (merges as top boundary of band 0 around y=42)
    draw.line([(32, 39), (w - 32, 39)], fill=(176, 148, 108), width=2)
    draw.line([(32, 44), (w - 32, 44)], fill=(196, 172, 136), width=1)

    # 8 interior writing rules + bottom rule (9 bands total, spacing 68px)
    for i in range(1, 10):
        y = 44 + i * 68
        draw.line([(32, y), (w - 32, y)], fill=(208, 191, 162), width=1)

    # Subtle bottom double rule accent
    draw.line([(32, 44 + 9 * 68 + 4), (w - 32, 44 + 9 * 68 + 4)], fill=(184, 158, 120), width=2)
    img.save(out_path)


def generate_red_academy(out_path: Path) -> None:
    """书院朱栏评语笺：宣纸白底 + 朱砂红文武眉栏 + 雅致绛灰横线。"""
    w, h = 596, 680
    img = _make_textured_base(w, h, (253, 250, 245), grain_sigma=1.6, seed=202)
    draw = ImageDraw.Draw(img)

    crimson = (184, 59, 43)
    crimson_light = (214, 168, 160)

    # Traditional double crimson top bar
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

    # Top header double blue-gray line at y=50..53
    draw.line([(20, 50), (w - 20, 50)], fill=(138, 168, 198), width=2)
    draw.line([(20, 54), (w - 20, 54)], fill=(165, 190, 214), width=1)

    # Horizontal sky-blue rules every 66px (9 bands)
    for i in range(1, 10):
        y = 54 + i * 66
        draw.line([(20, y), (w - 20, y)], fill=(176, 200, 222), width=1)

    # Classic vertical double pink-red margin lines at x=62, 66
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

    # Traditional delicate L-corner ornaments (never interfere with full-width horizontal rule detection)
    m, arm = 18, 22
    for cx, cy, dx, dy in (
        (m, m, 1, 1),
        (w - 1 - m, m, -1, 1),
        (m, h - 1 - m, 1, -1),
        (w - 1 - m, h - 1 - m, -1, -1),
    ):
        draw.line([(cx, cy), (cx + dx * arm, cy)], fill=corner_col, width=2)
        draw.line([(cx, cy), (cx, cy + dy * arm)], fill=corner_col, width=2)

    # 10 horizontal rules -> 9 bands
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


def main() -> None:
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    generate_warm_ivory(PAPERS_DIR / "warm-ivory.png")
    generate_red_academy(PAPERS_DIR / "red-academy.png")
    generate_campus_note(PAPERS_DIR / "campus-note.png")
    generate_bamboo_green(PAPERS_DIR / "bamboo-green.png")
    generate_kraft_vintage(PAPERS_DIR / "kraft-vintage.png")
    print(f"Generated 5 stationery templates in {PAPERS_DIR}")


if __name__ == "__main__":
    main()
