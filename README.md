# 尺素 · 中文手写信笺与实拍笔记工坊

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Dependency](https://img.shields.io/badge/依赖-仅需%20Pillow-15803d)
![License](https://img.shields.io/badge/License-MIT-b83b2b)

**把普通纯文本一键变成「像真人用钢笔/中性笔写在纸上、再用手机随手拍出来」的手写信笺与原稿纸照片。**

---

## 这个项目是干什么的？

在日常教学、内容创作或书信往来中，纯电脑打印的文档往往显得冰冷生硬，而纯靠人工手写几十份评语或长篇摘抄又极其耗时。市面上常见的“手写生成器”大多参数晦涩、不支持自动识别横线，且生成的字迹要么像死板的电脑字库复读机，要么东倒西歪扭曲失真。

**本项目提供了一套开箱即用的中文手写排版与实拍合成方案**（包含可视化网页工坊、命令行工具与 Python 开发库），只需输入一段文字或导入一份 Excel/CSV 名单，即可自动完成分段缩进、标点避头尾、真实手写微扰以及桌面光影实拍合成。

### 典型适用场景

- **教师评语与作业批阅**：期末评语、课程寄语、导师推荐意见支持单张精调，也支持直接导入全班 `CSV` 名单，一键批量生成带学生抬头、老师署名与日期的全套手写评语图。
- **读书摘抄与图文创作**：搭配书院朱栏笺、道林米黄笺或红/绿方格原稿纸，快速制作小红书、公众号、播客封面常用的高颜值手写金句卡与读书札记。
- **手写书信与纪念赠言**：制作温暖自然的手写感谢信、道歉信、节日贺卡或毕业纪念册留言。
- **课堂笔记与手写文稿排版**：支持上传你自己拍的或扫描的任意空白横线本照片，系统自动识别每一条横线的位置与左右边距并完成贴线书写。

---

## 效果预览

| 午后窗影实拍 · 张清平硬笔楷书 · 书院朱栏笺 | 胡桃木桌实拍 · 清秀手书体 · 绿格原稿纸 | 亚麻桌垫实拍 · 鸿雷行书 · 学院双红线笔记页 |
| :---: | :---: | :---: |
| ![午后窗影实拍](examples/preview_photo_sunlit.png) | ![绿格原稿纸实拍](examples/preview_grid_green.png) | ![学院笔记预览](examples/preview_campus.png) |

---

## 核心特性

1. **真硬笔书法字帖 + 消除“同字复读机感”**
   - 精选内置 **6 款名家硬笔楷书/行书字帖**（覆盖 GB2312 一级字库 3,716 常用字零缺字），亦支持在网页端一键导入本地任意 `.ttf` / `.otf` 字体。
   - 独创 **2x 超采样手腕连贯姿态 + 单字 `3×3` 弹性网格异形（Mesh Warp）**：整行保持自然的书写倾角过渡，同时让同一句话里重复出现的“的”、“老师”、“问题”在笔画舒展度与墨色浓淡上产生细微差异，告别机械复制感。
2. **一键「手机随手拍」物理光影合成**
   - 内置 **午后窗影（`sunlit`）**、**胡桃木书桌（`wood`）**、**亚麻灰桌垫（`linen`）** 三种实景桌面，自动叠加 1.5°~3° 手机俯拍微透视、纸面自然微弯曲、双层接触投影、斜射斑驳窗影与镜头 CMOS 颗粒感；也可随时切回纯净的 **平面电子稿（`none`）**。
3. **横线信笺 + 方格原稿纸双排版引擎**
   - **横线信笺模式**：自动段落折行、段首两字缩进、段落末行自然左对齐、中文标点避头尾与跨字库左下角基线对齐，保持 `AI`、`Python`、`2026` 等西文与数字紧凑不拆散；支持自动识别任意自定义横线纸的横线 `y` 坐标与版心边距。
   - **方格原稿纸模式**：严格遵循中文作文格规范——段首自动空两格、两位半角英文/数字（如 `AI`、`20`、`26`）自动成对合占一格、行末标点自动避头悬挂。
4. **「尺素」桌面级交互式网页工坊（零前端依赖）**
   - 仅依赖 `Pillow` 与 Python 标准库即可启动本地三栏可视化工作台，实时预览字帖、信纸、墨色与光影效果，支持 `Ctrl + S` 秒导高清 PNG，以及 CSV 名册点击逐人预览与一键打包下载 ZIP。

---

## 安装与环境要求

- Python 3.10 或更高版本
- 仅需 `Pillow` 一个第三方库

```powershell
git clone https://github.com/weicode703/handwritten-comment-template.git
cd handwritten-comment-template
python -m pip install -r requirements.txt
```

---

## 快速使用指南

### 方式一：启动可视化网页工坊（最推荐）

```powershell
python web_ui.py
# 或指定端口启动：python template.py --web --port 7860
```

运行后浏览器会自动打开 `http://127.0.0.1:7860`：
- **左栏（信笺文稿 / 名册批量）**：输入抬头、正文、署名、日期；切换到“名册批量批阅”可导入 CSV，点击任意学生姓名即可在中央画布实时预览其专属手写页。
- **中栏（点阵桌垫画布）**：实时查看渲染成品，底部工具坞支持“换一版随机笔迹”、“显示版心校准标尺”及视图缩放。
- **右栏（精调检查器）**：直观点击切换实拍光影场景、6 款字帖卡片、8 款信纸与方格稿纸、5 种经典墨水颜色及行气参数。

### 方式二：命令行直接生成

**1. 生成「午后窗影实拍 + 书院朱栏笺 + 张清平硬笔楷书」单张评语：**

```powershell
python template.py `
  --paper-preset red-academy `
  --font-preset qingping `
  --text-file examples/comment.txt `
  --header "林晓涵同学：" `
  --signature "陈老师" `
  --date "2026年11月30日" `
  --align-mode rule `
  --font-size 26 `
  --jitter 0.70 `
  --stroke-warp 0.55 `
  --photo-scene sunlit `
  --output output/photo_sunlit.png
```

**2. 生成「绿格原稿纸 + 胡桃木书桌实拍 + 清秀手书体」读书札记：**

```powershell
python template.py `
  --paper-preset grid-green `
  --font-preset shoushu `
  --text-file examples/comment.txt `
  --header "读书札记：" `
  --signature "2026年冬" `
  --font-size 25 `
  --jitter 0.70 `
  --stroke-warp 0.55 `
  --photo-scene wood `
  --output output/grid_wood.png
```

**3. 导入 CSV 批量生成全班手写评语（兼容 UTF-8 与 Excel 导出的 GBK 编码）：**

```powershell
python template.py `
  --batch examples/batch_comments.csv `
  --paper-preset warm-ivory `
  --font-preset honglei `
  --ink-preset blue-black `
  --align-mode rule `
  --jitter 0.75 `
  --photo-scene sunlit `
  --output-dir output/batch
```

### 方式三：作为 Python 模块调用

```python
from pathlib import Path
from handwritten_comment import PAPER_PRESETS, FONT_PRESETS, RenderConfig, render_comment_to_files

cfg = RenderConfig(
    paper=PAPER_PRESETS["red-academy"].path,
    font_path=FONT_PRESETS["qingping"].path,
    align_mode="rule",
    font_size=26,
    jitter=0.70,
    stroke_warp=0.55,
    photo_scene="sunlit",
    header="林晓涵同学：",
    signature="陈老师",
    date="2026年11月30日",
)
saved_files = render_comment_to_files(
    "课堂表现优异，善于运用AI与Python探索实际数据问题，继续加油！",
    Path("output/lin_comment.png"),
    cfg,
)
```

---

## 内置模板与常用参数一览

### 内置预设速查
- **6 款书法手写字帖（`--font-preset`）**：
  - `qingping`：**张清平楷**（名家秀逸硬笔楷书，默认）
  - `shoushu`：**清秀手书**（温润饱满钢笔楷书）
  - `honglei`：**鸿雷行书**（潇洒名师批阅钢笔行书）
  - `chunfeng`：**演示春风**（舒展俊秀硬笔行楷）
  - `xinye`：**新叶纤楷**（修长文艺学霸笔记风）
  - `yshi`：**悠然小楷**（古典清隽小楷）
- **8 款信笺与原稿纸（`--paper-preset`）**：
  - 横线信笺：`classic`（素白经典）、`red-academy`（书院朱栏）、`warm-ivory`（道林米黄）、`campus-note`（学院双红线笔记）、`bamboo-green`（竹青护眼）、`kraft-vintage`（复古牛皮）
  - 方格稿纸：`grid-green`（18×13 绿格原稿纸）、`grid-red`（18×13 红格作文笺）
- **4 种实拍场景（`--photo-scene`）**：`none`（平面电子稿）、`sunlit`（午后窗影）、`wood`（胡桃木桌）、`linen`（亚麻桌垫）
- **5 种经典墨色（`--ink-preset`）**：`carbon`（松烟碳黑）、`black`（极黑中性）、`blue-black`（蓝黑钢笔）、`blue`（群青圆珠）、`red`（朱砂批阅）

### 主要命令行参数

| 参数 | 作用说明 | 默认值 |
| :--- | :--- | :--- |
| `--text-file` / `--text` | 输入文本文件路径或直接传入文本字符串 | — |
| `--batch` / `--output-dir` | CSV/JSON 批量名册路径及输出文件夹 | — |
| `--paper-preset` / `--paper` | 选择内置信纸/稿纸预设，或传入自定义底图路径 | `classic` |
| `--font-preset` / `--font` | 选择内置字帖预设，或传入自定义 `.ttf`/`.otf` 路径 | `qingping` |
| `--rules` / `--left` / `--right` | 横线纵坐标列表与左右边界（默认 `auto` 自动从图像识别） | `auto` |
| `--align-mode` | 横线着线方式：`rule`（贴下横线书写）或 `center`（行间居中） | `center` |
| `--font-size` | 正文字号像素大小 | `24` |
| `--first-line-indent` | 自然段首行缩进像素（原稿纸模式下自动折算为空格数） | `48` |
| `--jitter` | 手写行气微扰强度（推荐 `0.65 ~ 0.90`） | `0.0` |
| `--stroke-warp` | 单字 `3×3` 弹性网格异形强度（默认随 `--jitter` 自动匹配） | 自动 |
| `--photo-scene` / `--photo-strength` | 手机桌面实拍光影场景及透视光影强度 | `none` / `1.0` |
| `--header` / `--signature` / `--date` | 顶格称呼抬头、右对齐落款署名与日期 | 无 |
| `--debug-layout` | 在输出图上绘制识别到的横线坐标、边距与基线校准辅助线 | 关闭 |
| `--web` / `--port` | 启动本地浏览器可视化排版工坊及监听端口 | `7860` |

---

## 项目结构

```text
handwritten-comment-template/
├── handwritten_comment/     # 核心引擎包
│   ├── config.py            # 配置模型与字体/信纸/原稿纸预设定义
│   ├── detector.py          # 自定义横线纸自动横线检测与版心测算
│   ├── layout.py            # 中西文分词、标点避头尾折行与分页逻辑
│   ├── grid_layout.py       # 方格原稿纸占格、双半角合格与避头悬挂算法
│   ├── renderer.py          # 2x 超采样手腕连贯渲染、单字网格异形与墨色融合
│   ├── photo.py             # 手机俯拍透视、纸面微曲率与桌面光影实景合成
│   ├── batch.py             # CSV / JSON 批量名册读取与高速缓存渲染
│   ├── web.py / studio.html # 「尺素」三栏交互式网页工坊服务端与前端
│   └── cli.py               # 命令行解析入口
├── assets/                  # 内置素白横线纸与 7 款信笺/原稿纸高清底图
├── fonts/                   # 内置 6 款硬笔书法手写字体及授权说明
├── examples/                # 示例文本、CSV 批量名册样例与渲染预览图
├── scripts/                 # 信笺与方格稿纸底图生成脚本
├── tests/                   # 自动化单元与集成测试套件
├── template.py              # 命令行快捷入口（向后兼容旧版参数）
└── web_ui.py                # 网页工坊一键启动入口
```

## 运行测试

```powershell
python -m unittest discover -s tests -v
```

## 开源协议与字体声明

- 模板与渲染引擎代码采用 [MIT License](LICENSE)。
- `fonts/` 目录内附带的字体版权归各原作者所有，具体授权说明与来源见 [`fonts/FONTS_LICENSE.md`](fonts/FONTS_LICENSE.md) 及 [`fonts/OFL.txt`](fonts/OFL.txt)，仅供排版渲染免费使用，请勿单独出售字体文件。
