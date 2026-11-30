# 尺素 · 中文手写信笺与实拍笔记工坊

把中英文混排文稿渲染为**肉眼难辨真假的真实手写信笺与实拍笔记照片**。内置 **6 款开源硬笔真迹手写字体**、**8 款横线信笺与红/绿方格原稿纸**、**人体手腕连贯姿态与单字微弹性异形** 以及 **手机俯拍透视光影滤镜**。

## 效果预览

| 午后窗影实拍 + 清松中性笔二号 | 绿格原稿纸 + 清松学霸笔记七号 | 学院笔记页 + 清松钢笔连笔八号 |
| :---: | :---: | :---: |
| ![午后窗影实拍](examples/preview_photo_sunlit.png) | ![绿格原稿纸实拍](examples/preview_grid_green.png) | ![学院笔记预览](examples/preview_campus.png) |

## 核心亮点

- **消除“字库复读机感”（Per-Glyph `3×3` Mesh Warp）**：每个汉字在 2x 超采样图层上独立施加连续双线性网格弹性形变、微切变与笔压浓淡波动，同一行出现多个“的”、“老师”、“问题”时笔画开合各不相同。
- **一键「手机随手拍」物理光影合成（`--photo-scene`）**：内置 **午后窗影（`sunlit`）**、**胡桃木书桌（`wood`）**、**亚麻灰桌垫（`linen`）** 三种实景拍摄环境，模拟 1.5°~3° 俯拍微透视、纸面微曲率起伏、双层接触投影、斑驳窗影与镜头 CMOS 颗粒。
- **横线信笺 + 方格原稿纸双引擎**：
  - **横线模式**：自动段落折行、中文标点避头尾、自动检测任意自定义横线纸坐标；
  - **原稿纸占格模式**：遵循中文稿纸规范（段首空两格、双位数字/英文如 `AI`、`20` 自动双字合占一格、行末标点合规避头悬挂）。
- **5 款开源字帖 + 8 款信纸稿纸 + 网页实时工坊**：零额外依赖启动本地桌面级三栏排版工坊，支持单张精调与 CSV 整班名册逐人预览及打包下载。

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

### 2. 命令行生成示例

**① 午后窗影手机实拍 + 书院朱栏笺 + 霞鹜文楷 + 同字弹性异形：**

```powershell
python template.py `
  --paper-preset red-academy `
  --font-preset wenkai `
  --text-file examples/comment.txt `
  --header "林晓涵同学：" `
  --signature "陈老师" `
  --date "2026年11月30日" `
  --align-mode rule `
  --jitter 0.95 `
  --stroke-warp 0.95 `
  --photo-scene sunlit `
  --output output/photo_sunlit.png
```

**② 绿格原稿纸 + 胡桃木桌实拍 + 悠然小楷：**

```powershell
python template.py `
  --paper-preset grid-green `
  --font-preset yshi `
  --text-file examples/comment.txt `
  --header "读书札记：" `
  --signature "2026年冬" `
  --jitter 0.85 `
  --stroke-warp 0.90 `
  --photo-scene wood `
  --output output/grid_wood.png
```

**③ CSV / JSON 批量导出整班评语：**

```powershell
python template.py `
  --batch examples/batch_comments.csv `
  --paper-preset warm-ivory `
  --font-preset longcang `
  --align-mode rule `
  --jitter 0.95 `
  --photo-scene sunlit `
  --output-dir output/batch
```

## 内置模板参数速查

- **`--font-preset`**：`jason2`（清松二号 · 清朗中性笔，默认）、`jason7`（清松七号 · 隽秀学霸体）、`jason8`（清松八号 · 潇洒钢笔连笔）、`jason1`（清松一号 · 温润圆珠笔）、`yshi`（悠然小楷）、`wenkai`（霞鹜文楷）
- **`--paper-preset`**：`classic`（素白经典）、`red-academy`（书院朱栏）、`warm-ivory`（道林米黄）、`campus-note`（学院笔记）、`grid-green`（绿格稿纸）、`grid-red`（红格作文）、`bamboo-green`（竹青护眼）、`kraft-vintage`（复古牛皮）
- **`--photo-scene`**：`none`（平面电子稿）、`sunlit`（午后窗影）、`wood`（胡桃木桌）、`linen`（亚麻桌垫）

## 运行单元测试

```powershell
python -m unittest discover -s tests -v
```

## 字体与代码授权

- 5 款内置开源字体来源见 [`fonts/FONTS_LICENSE.md`](fonts/FONTS_LICENSE.md)，均采用 SIL Open Font License 1.1（[`fonts/OFL.txt`](fonts/OFL.txt)）。
- 模板与渲染引擎代码采用 MIT License，见 [`LICENSE`](LICENSE)。
