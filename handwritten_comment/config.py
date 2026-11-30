from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
FONTS_DIR = PROJECT_ROOT / "fonts"
ASSETS_DIR = PROJECT_ROOT / "assets"
PAPERS_DIR = ASSETS_DIR / "papers"

DEFAULT_FONT_PATH = FONTS_DIR / "JasonHandwriting2-Regular.ttf"
if not DEFAULT_FONT_PATH.is_file():
    DEFAULT_FONT_PATH = FONTS_DIR / "YShiWrittenSC-Regular.ttf"
DEFAULT_PAPER_PATH = ASSETS_DIR / "ruled-paper.png"

WrapMode = Literal["wrap", "manual"]
AlignMode = Literal["center", "rule"]
PhotoScene = Literal["none", "sunlit", "wood", "linen"]


@dataclass(frozen=True, slots=True)
class GridGeometry:
    """Geometry for squared manuscript paper (方格原稿纸)."""

    cols: int
    rows: int
    x0: int
    y0: int
    cell_w: int
    cell_h: int
    row_gap: int

    @property
    def row_pitch(self) -> int:
        return self.cell_h + self.row_gap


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
    kind: Literal["ruled", "grid"] = "ruled"
    default_left: int | None = None
    default_right: int | None = None
    grid: GridGeometry | None = None

    @property
    def path(self) -> Path:
        return PROJECT_ROOT / self.rel_path


DEFAULT_MANUSCRIPT_GRID = GridGeometry(
    cols=18,
    rows=13,
    x0=46,
    y0=52,
    cell_w=28,
    cell_h=28,
    row_gap=15,
)

FONT_PRESETS: dict[str, FontPreset] = {
    "jason2": FontPreset("jason2", "清松二号", "清朗0.5中性笔", "JasonHandwriting2-Regular.ttf"),
    "jason7": FontPreset("jason7", "清松七号", "隽秀学霸笔记", "JasonHandwriting7p-Regular.ttf"),
    "jason8": FontPreset("jason8", "清松八号", "潇洒钢笔连笔", "JasonHandwriting8p-Regular.ttf"),
    "jason1": FontPreset("jason1", "清松一号", "温润日常圆珠", "JasonHandwriting1-Regular.ttf"),
    "yshi": FontPreset("yshi", "悠然小楷", "纤细针管硬笔", "YShiWrittenSC-Regular.ttf"),
    "wenkai": FontPreset("wenkai", "霞鹜文楷", "端庄书卷正楷", "LXGWWenKai-Regular.ttf"),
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
    "grid-green": PaperPreset(
        "grid-green",
        "绿格稿纸",
        "经典原稿方格纸",
        "assets/papers/grid-green.png",
        "#f9fbf7",
        "#4d9164",
        kind="grid",
        grid=DEFAULT_MANUSCRIPT_GRID,
    ),
    "grid-red": PaperPreset(
        "grid-red",
        "红格作文",
        "朱丝栏方格信笺",
        "assets/papers/grid-red.png",
        "#fcf8ef",
        "#c65848",
        kind="grid",
        grid=DEFAULT_MANUSCRIPT_GRID,
    ),
    "bamboo-green": PaperPreset(
        "bamboo-green",
        "竹青护眼",
        "豆绿折角手账笺",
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


def infer_preset_grid_for_path(paper_path: Path) -> GridGeometry | None:
    try:
        resolved = paper_path.resolve()
    except OSError:
        return None
    for p in PAPER_PRESETS.values():
        if p.grid is not None and p.path.resolve() == resolved:
            return p.grid
    return None


@dataclass(slots=True)
class PaperLayout:
    """Detected or user-configured ruled paper geometry."""

    width: int
    height: int
    rules: list[int]
    left: int
    right: int
    auto_detected: bool = False
    grid: GridGeometry | None = None

    @property
    def band_count(self) -> int:
        if self.grid is not None:
            return self.grid.rows
        return max(0, len(self.rules) - 1)

    @property
    def text_width(self) -> int:
        if self.grid is not None:
            return self.grid.cols * self.grid.cell_w
        return self.right - self.left


@dataclass(slots=True)
class RenderConfig:
    """Complete configuration for rendering handwritten comments."""

    paper: Path = field(default_factory=lambda: DEFAULT_PAPER_PATH)
    font_path: Path = field(default_factory=lambda: DEFAULT_FONT_PATH)
    rules: list[int] | None = None
    left: int | None = None
    right: int | None = None
    grid: GridGeometry | None = None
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
    stroke_warp: float | None = None     # None = auto-scale with jitter; 0.0..2.5 = explicit per-glyph elastic warp
    ragged_right: float = 0.0
    photo_scene: PhotoScene = "none"     # "none" | "sunlit" | "wood" | "linen"
    photo_strength: float = 1.0          # 0.2..2.0 camera perspective + lighting intensity
    seed: int | None = 42
    header: str | None = None
    signature: str | None = None
    date: str | None = None
    paginate: bool = True
    debug_layout: bool = False

    @property
    def effective_stroke_warp(self) -> float:
        if self.stroke_warp is not None:
            return max(0.0, min(2.5, self.stroke_warp))
        if self.jitter <= 0.0:
            return 0.0
        return min(1.5, self.jitter * 0.90)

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
        if self.stroke_warp is not None and (self.stroke_warp < 0 or self.stroke_warp > 3.0):
            raise ValueError(f"笔画异形强度需在 0.0..3.0 之间，当前为 {self.stroke_warp}")
        if self.photo_strength < 0.0 or self.photo_strength > 3.0:
            raise ValueError(f"实拍滤镜强度需在 0.0..3.0 之间，当前为 {self.photo_strength}")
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
