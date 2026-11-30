# 横线纸手写评语排版模板

把中文评语智能排到多款横线纸与信笺上，内置 **5 款开源手写字体** 与 **6 款信纸底图模板**，支持**自动段落折行与中文避头尾、自动识别任意横线纸坐标、2x 超采样真实手写微扰、抬头/落款/日期、超长自动分页、CSV 批量导出**以及**东方文具风网页实时排版工坊**。

## 效果预览

| 书院朱栏笺 + 霞鹜文楷 | 学院笔记页 + 龙藏手书 | 素白经典横线 + 悠然小楷 |
| :---: | :---: | :---: |
| ![书院朱栏预览](examples/preview_realistic.png) | ![学院笔记预览](examples/preview_campus.png) | ![标准排版预览](examples/preview.png) |

## 内置模板一览

### 5 款开源手写字体（`--font-preset`，均为 SIL OFL 1.1 免费商用授权）
- `yshi`：**悠然小楷** — 清秀工整硬笔手写（默认）
- `wenkai`：**霞鹜文楷** — 温润书卷硬笔正楷，字库极全
- `longcang`：**龙藏手书** — 随性自然日常水性笔笔记风
- `mashanzheng`：**马善政楷** — 苍劲流畅教师批阅楷行风
- `zhimangxing`：**志莽行书** — 飘逸潇洒连笔行书风
- 亦可通过 `--font` 或网页端 **“+ 本地字体”** 导入任意 `.ttf` / `.otf` 字体。

### 6 款横线与信笺模板（`--paper-preset`）
- `classic`：**素白经典** — 纯净白底灰线评语纸（`assets/ruled-paper.png`）
- `red-academy`：**书院朱栏** — 宣纸暖白底 + 朱砂红文武双眉线评语笺（`assets/papers/red-academy.png`）
- `warm-ivory`：**道林米黄** — 象牙暖底护眼书信笺（`assets/papers/warm-ivory.png`）
- `campus-note`：**学院笔记** — 天青蓝横线 + 左侧双道绯红竖向页边线活页纸（`assets/papers/campus-note.png`）
- `bamboo-green`：**竹青护眼** — 柔和豆绿底细框手账笺（`assets/papers/bamboo-green.png`）
- `kraft-vintage`：**复古牛皮** — 浅牛皮纸纤维颗粒质感书笺（`assets/papers/kraft-vintage.png`）
- 亦可通过 `--paper` 或网页端上传任意自定义横线纸图片，系统将自动提取所有横线坐标与左右版心。

## 环境要求

- Python 3.10 或更高版本
- Pillow

```powershell
python -m pip install -r requirements.txt
```

## 快速开始

### 1. 启动「尺素」交互式网页工坊（推荐）

```powershell
python web_ui.py
# 或：python template.py --web --port 7860
```

在网页工坊中可直观点击切换 **5 款字帖卡片** 与 **6 款微缩信纸卡片**、实时调节手写抖动与墨色、导入本地字体或横线底图，并支持单张 PNG 导出（`Ctrl + S`）与 CSV 名册逐人预览及一键打包 ZIP。

### 2. 命令行单张生成

```powershell
# 书院朱栏评语笺 + 霞鹜文楷 + 贴线自然手写 + 蓝黑钢笔墨水
python template.py `
  --paper-preset red-academy `
  --font-preset wenkai `
  --text-file examples/comment.txt `
  --header "教务评教组：" `
  --signature "2024级本科生代表" `
  --date "2026年11月30日" `
  --align-mode rule `
  --jitter 1.0 `
  --ink-preset blue-black `
  --output output/comment_academy.png
```

### 3. CSV / JSON 批量生成整班评语

```powershell
python template.py `
  --batch examples/batch_comments.csv `
  --paper-preset warm-ivory `
  --font-preset longcang `
  --align-mode rule `
  --jitter 0.95 `
  --output-dir output/batch
```

## 运行单元测试

```powershell
python -m unittest discover -s tests -v
```

## 字体与代码授权

- 5 款内置开源字体的详细来源说明见 [`fonts/FONTS_LICENSE.md`](fonts/FONTS_LICENSE.md)，均遵循 SIL Open Font License 1.1（[`fonts/OFL.txt`](fonts/OFL.txt)）。
- 模板代码与纸张生成脚本采用 MIT License，见根目录 [`LICENSE`](LICENSE)。
