from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
FONTS_DIR = PROJECT_ROOT / "fonts"
ASSETS_DIR = PROJECT_ROOT / "assets"
PAPERS_DIR = ASSETS_DIR / "papers"

DEFAULT_FONT_PATH = FONTS_DIR / "YShiWrittenSC-Regular.ttf"
DEFAULT_PAPER_PATH = ASSETS_DIR / "ruled-paper.png"

WrapMode = Literal["wrap", "manual"]
AlignMode = Literal["center", "rule"]


@dataclass(frozen=True, slots=True)
class FontPreset:
    key: str
    name: str
    subtitle: str
    filename: str

    @property
    def path(self) -> Path:
        return FONTS_DIR / self.filename


@dataclass(frozen=True, slots=True)
class PaperPreset:
    key: str
    name: str
    subtitle: str
    rel_path: str
    swatch_bg: str
    swatch_line: str
    default_left: int | None = None
    default_right: int | None = None

    @property
    def path(self) -> Path:
        return PROJECT_ROOT / self.rel_path


FONT_PRESETS: dict[str, FontPreset] = {
    "yshi": FontPreset("yshi", "悠然小楷", "清秀工整硬笔", "YShiWrittenSC-Regular.ttf"),
    "wenkai": FontPreset("wenkai", "霞鹜文楷", "温润书卷正楷", "LXGWWenKai-Regular.ttf"),
    "longcang": FontPreset("longcang", "龙藏手书", "随性日常笔记", "LongCang-Regular.ttf"),
    "mashanzheng": FontPreset("mashanzheng", "马善政楷", "苍劲教师批阅", "MaShanZheng-Regular.ttf"),
    "zhimangxing": FontPreset("zhimangxing", "志莽行书", "潇洒连笔行书", "ZhiMangXing-Regular.ttf"),
}

PAPER_PRESETS: dict[str, PaperPreset] = {
    "classic": PaperPreset(
        "classic",
        "素白经典",
        "简约灰线评语纸",
        "assets/ruled-paper.png",
        "#ffffff",
        "#9ca3af",
    ),
    "red-academy": PaperPreset(
        "red-academy",
        "书院朱栏",
        "红头文武眉线笺",
        "assets/papers/red-academy.png",
        "#fdfaf5",
        "#b83b2b",
    ),
    "warm-ivory": PaperPreset(
        "warm-ivory",
        "道林米黄",
        "古典暖褐书信笺",
        "assets/papers/warm-ivory.png",
        "#faf5e8",
        "#b0946c",
    ),
    "campus-note": PaperPreset(
        "campus-note",
        "学院笔记",
        "双竖红线活页纸",
        "assets/papers/campus-note.png",
        "#fbfcfa",
        "#8aa8c6",
        default_left=78,
        default_right=562,
    ),
    "bamboo-green": PaperPreset(
        "bamboo-green",
        "竹青护眼",
        "豆绿细框手账笺",
        "assets/papers/bamboo-green.png",
        "#eff5ed",
        "#8eac8c",
    ),
    "kraft-vintage": PaperPreset(
        "kraft-vintage",
        "复古牛皮",
        "肌理颗粒羊皮笺",
        "assets/papers/kraft-vintage.png",
        "#eee1ca",
        "#927858",
    ),
}

INK_PRESETS: dict[str, tuple[int, int, int]] = {
    "carbon": (49, 49, 49),       # 松烟碳黑（默认）
    "black": (26, 26, 28),        # 极黑中性笔
    "blue-black": (32, 52, 88),   # 蓝黑钢笔水
    "blue": (28, 78, 168),        # 群青圆珠笔
    "red": (182, 41, 41),         # 朱砂批阅红
}


def available_font_presets() -> list[FontPreset]:
    return [p for p in FONT_PRESETS.values() if p.path.is_file()]


def available_paper_presets() -> list[PaperPreset]:
    return [p for p in PAPER_PRESETS.values() if p.path.is_file()]


@dataclass(slots=True)
class PaperLayout:
    """Detected or user-configured ruled paper geometry."""

    width: int
    height: int
    rules: list[int]
    left: int
    right: int
    auto_detected: bool = False

    @property
    def band_count(self) -> int:
        return max(0, len(self.rules) - 1)

    @property
    def text_width(self) -> int:
        return self.right - self.left


@dataclass(slots=True)
class RenderConfig:
    """Complete configuration for rendering handwritten comments."""

    paper: Path = field(default_factory=lambda: DEFAULT_PAPER_PATH)
    font_path: Path = field(default_factory=lambda: DEFAULT_FONT_PATH)
    rules: list[int] | None = None
    left: int | None = None
    right: int | None = None
    margin_padding: int = 10
    first_line_indent: int = 48
    font_size: int = 24
    baseline_adjust: int = 2
    rule_gap: int = 6
    ink: tuple[int, int, int] = (49, 49, 49)
    wrap_mode: WrapMode = "wrap"
    align_mode: AlignMode = "center"
    hanging_punctuation: bool = True
    preserve_blank_lines: bool = False
    force_justify_last: bool = False
    jitter: float = 0.0
    ragged_right: float = 0.0
    seed: int | None = 42
    header: str | None = None
    signature: str | None = None
    date: str | None = None
    paginate: bool = True
    debug_layout: bool = False

    def validate(self) -> None:
        if not self.paper.is_file():
            raise FileNotFoundError(f"未找到信纸图片: {self.paper}")
        if not self.font_path.is_file():
            raise FileNotFoundError(f"未找到字体文件: {self.font_path}")
        if self.font_size < 8 or self.font_size > 200:
            raise ValueError(f"字号需在 8..200 之间，当前为 {self.font_size}")
        if self.first_line_indent < 0:
            raise ValueError(f"首行缩进不能为负数，当前为 {self.first_line_indent}")
        if self.jitter < 0 or self.jitter > 5.0:
            raise ValueError(f"手写微扰范围需在 0.0..5.0 之间，当前为 {self.jitter}")
        if len(self.ink) != 3 or any(c < 0 or c > 255 for c in self.ink):
            raise ValueError(f"墨水 RGB 每个通道需在 0..255 之间，当前为 {self.ink}")
        if self.left is not None and self.right is not None and self.left >= self.right:
            raise ValueError(f"左边界 ({self.left}) 必须小于右边界 ({self.right})")
        if self.rules is not None:
            if len(self.rules) < 2:
                raise ValueError("横线坐标至少需要 2 条")
            if any(a >= b for a, b in zip(self.rules, self.rules[1:])):
                raise ValueError(f"横线纵坐标必须从上到下严格递增: {self.rules}")


@dataclass(slots=True)
class LayoutLine:
    """A single positioned logical row assigned to a writing band."""

    text: str
    indent: int = 0
    justify: bool = False
    align: Literal["left", "right"] = "left"
    is_blank: bool = False
