from __future__ import annotations

from statistics import median
from PIL import Image

from .config import PaperLayout, RenderConfig


def parse_rules_arg(value: str) -> list[int] | None:
    """Parse '--rules' CLI string ('auto' or comma-separated integers)."""
    cleaned = value.strip().lower()
    if not cleaned or cleaned == "auto":
        return None
    rules = [int(item.strip()) for item in value.split(",") if item.strip()]
    if len(rules) < 2:
        raise ValueError("rules needs at least two y coordinates")
    if any(a >= b for a, b in zip(rules, rules[1:])):
        raise ValueError("rules y coordinates must be strictly increasing")
    return rules


def auto_detect_paper(
    image: Image.Image,
    *,
    margin_padding: int = 10,
    fallback_font_size: int = 24,
) -> PaperLayout:
    """Automatically detect horizontal rule y-positions and left/right bounds from a paper image."""
    gray = image.convert("L")
    width, height = gray.size

    sample_x0 = int(width * 0.15)
    sample_x1 = max(sample_x0 + 1, int(width * 0.85))
    row_strip = gray.crop((sample_x0, 0, sample_x1, height)).resize((1, height), Image.Resampling.BOX)
    row_means = [float(row_strip.getpixel((0, y))) for y in range(height)]

    bg_level = float(median(row_means))
    darkest = min(row_means)
    contrast_span = bg_level - darkest

    rules: list[int] = []
    if contrast_span >= 10.0:
        threshold = bg_level - max(8.0, contrast_span * 0.25)
        candidate_rows = [y for y, val in enumerate(row_means) if val <= threshold]

        # Group nearby dark rows (anti-aliased rule thickness 1..4px) and pick darkest center
        clusters: list[list[int]] = []
        for y in candidate_rows:
            if not clusters or y - clusters[-1][-1] > 5:
                clusters.append([y])
            else:
                clusters[-1].append(y)

        # Verify each cluster actually forms a continuous horizontal segment across most of the center
        pixels = gray.load()
        check_span = sample_x1 - sample_x0
        pixel_thresh = bg_level - max(10.0, contrast_span * 0.22)
        for cluster in clusters:
            best_y = min(cluster, key=lambda r: row_means[r])
            dark_count = sum(
                1
                for x in range(sample_x0, sample_x1)
                if min(
                    pixels[x, max(0, best_y - 1)],
                    pixels[x, best_y],
                    pixels[x, min(height - 1, best_y + 1)],
                )
                <= pixel_thresh
            )
            if dark_count >= check_span * 0.70:
                rules.append(best_y)

    # Filter out spurious irregular lines if regular spacing exists
    if len(rules) >= 3:
        gaps = [b - a for a, b in zip(rules, rules[1:])]
        med_gap = median(gaps)
        filtered = [rules[0]]
        for r in rules[1:]:
            if r - filtered[-1] >= med_gap * 0.45:
                filtered.append(r)
        rules = filtered

    # Detect left and right rule x-endpoints
    if len(rules) >= 2:
        pixels = gray.load()
        pixel_thresh = bg_level - max(10.0, contrast_span * 0.22)
        left_ends: list[int] = []
        right_ends: list[int] = []
        for ry in rules:
            y_lo = max(0, ry - 1)
            y_hi = min(height - 1, ry + 1)
            lx = next(
                (
                    x
                    for x in range(width // 2)
                    if min(pixels[x, y_lo], pixels[x, ry], pixels[x, y_hi]) <= pixel_thresh
                ),
                None,
            )
            rx = next(
                (
                    x
                    for x in range(width - 1, width // 2, -1)
                    if min(pixels[x, y_lo], pixels[x, ry], pixels[x, y_hi]) <= pixel_thresh
                ),
                None,
            )
            if lx is not None and rx is not None and rx - lx > width * 0.4:
                left_ends.append(lx)
                right_ends.append(rx)

        if left_ends and right_ends:
            rule_left = int(round(median(left_ends)))
            rule_right = int(round(median(right_ends)))
        else:
            rule_left = int(width * 0.05)
            rule_right = int(width * 0.95)

        left = min(width - 20, max(0, rule_left + margin_padding))
        right = max(left + 40, min(width, rule_right - margin_padding))
        return PaperLayout(
            width=width,
            height=height,
            rules=rules,
            left=left,
            right=right,
            auto_detected=True,
        )

    # Fallback for completely blank / unruled background images
    top_margin = max(24, int(height * 0.06))
    bottom_margin = max(24, int(height * 0.06))
    band_h = max(int(fallback_font_size * 2.6), 48)
    virtual_rules = list(range(top_margin, height - bottom_margin + 1, band_h))
    if len(virtual_rules) < 2:
        virtual_rules = [max(4, int(height * 0.1)), max(20, int(height * 0.9))]
    left = max(16, int(width * 0.08))
    right = max(left + 40, int(width * 0.92))
    return PaperLayout(
        width=width,
        height=height,
        rules=virtual_rules,
        left=left,
        right=right,
        auto_detected=True,
    )


def resolve_paper_layout(image: Image.Image, config: RenderConfig) -> PaperLayout:
    """Combine user overrides in RenderConfig with auto-detected paper layout."""
    width, height = image.size
    if config.rules is not None and config.left is not None and config.right is not None:
        layout = PaperLayout(
            width=width,
            height=height,
            rules=list(config.rules),
            left=config.left,
            right=config.right,
            auto_detected=False,
        )
    else:
        detected = auto_detect_paper(
            image,
            margin_padding=config.margin_padding,
            fallback_font_size=config.font_size,
        )
        layout = PaperLayout(
            width=width,
            height=height,
            rules=list(config.rules) if config.rules is not None else detected.rules,
            left=config.left if config.left is not None else detected.left,
            right=config.right if config.right is not None else detected.right,
            auto_detected=(
                config.rules is None or config.left is None or config.right is None
            ),
        )

    if layout.left < 0 or layout.right > width or layout.left >= layout.right:
        raise ValueError(
            f"左右边界范围无效 [{layout.left}, {layout.right}]（纸张宽度 {width}px，需满足 0 <= 左边界 < 右边界 <= {width}；清空输入框可恢复自动识别）"
        )
    if any(r < 0 or r >= height for r in layout.rules):
        raise ValueError(
            f"横线纵坐标 {layout.rules} 超出纸张高度范围 0..{height - 1}"
        )
    return layout
