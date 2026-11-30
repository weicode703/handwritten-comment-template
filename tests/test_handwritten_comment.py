from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from PIL import Image

from handwritten_comment import (
    DEFAULT_FONT_PATH,
    DEFAULT_MANUSCRIPT_GRID,
    DEFAULT_PAPER_PATH,
    FONT_PRESETS,
    PAPER_PRESETS,
    RenderConfig,
    apply_photo_realism,
    auto_detect_paper,
    available_font_presets,
    available_paper_presets,
    build_grid_pages,
    build_layout_lines,
    can_insert_gap,
    render_batch_to_dir,
    render_comment_images,
    render_comment_to_files,
    wrap_paragraph,
)
from handwritten_comment.layout import CLOSING_PUNCTUATION, OPENING_PUNCTUATION
from handwritten_comment.renderer import get_cached_font
from handwritten_comment.web import _StudioHandler


class TestHandwrittenComment(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.font = get_cached_font(str(DEFAULT_FONT_PATH), 24)
        cls.compact_font = get_cached_font(str(DEFAULT_FONT_PATH), round(24 * 0.62))
        cls.paper_img = Image.open(DEFAULT_PAPER_PATH).convert("RGB")

    def test_auto_detect_builtin_ruled_paper(self) -> None:
        layout = auto_detect_paper(self.paper_img, margin_padding=10)
        self.assertEqual(layout.width, 596)
        self.assertEqual(layout.height, 657)
        # Built-in ruled-paper.png has 10 horizontal rules (9 bands)
        self.assertEqual(len(layout.rules), 10)
        self.assertEqual(layout.band_count, 9)
        self.assertTrue(30 <= layout.left <= 38)
        self.assertTrue(558 <= layout.right <= 568)

    def test_auto_detect_blank_paper_fallback(self) -> None:
        blank = Image.new("RGB", (500, 600), (252, 250, 245))
        layout = auto_detect_paper(blank, fallback_font_size=24)
        self.assertGreaterEqual(layout.band_count, 5)
        self.assertLess(layout.left, layout.right)

    def test_ascii_words_and_numbers_not_split_by_gap(self) -> None:
        self.assertFalse(can_insert_gap("A", "I"))
        self.assertFalse(can_insert_gap("2", "0"))
        self.assertFalse(can_insert_gap("9", "."))
        self.assertFalse(can_insert_gap(".", "5"))
        self.assertTrue(can_insert_gap("用", "A"))
        self.assertTrue(can_insert_gap("I", "赋"))
        self.assertFalse(can_insert_gap("新", "。"))
        self.assertFalse(can_insert_gap("（", "大"))

    def test_kinsoku_no_leading_closing_or_trailing_opening_punct(self) -> None:
        # Construct text where closing/opening punctuation lands right around line boundaries
        text = (
            "老师善于运用AI赋能课堂教学创新，组织小组讨论和翻转课堂，"
            "鼓励我们主动思考“深度学习”与《数据结构》的核心思想！"
        )
        for box_w in (320, 360, 400, 450, 520):
            lines = wrap_paragraph(
                text,
                box_width=box_w,
                first_line_indent=48,
                font=self.font,
                compact_font=self.compact_font,
            )
            self.assertGreaterEqual(len(lines), 2)
            for idx, line in enumerate(lines):
                self.assertTrue(line.text)
                if idx > 0:
                    self.assertNotIn(line.text[0], CLOSING_PUNCTUATION)
                if idx < len(lines) - 1:
                    self.assertNotIn(line.text[-1], OPENING_PUNCTUATION)
                    self.assertTrue(line.justify)
            # Last line of paragraph must NOT be force-justified by default
            self.assertFalse(lines[-1].justify)

    def test_multi_paragraph_indent_and_header_signature(self) -> None:
        cfg = RenderConfig(
            header="王同学：",
            signature="李老师",
            date="2026年11月30日",
            first_line_indent=48,
        )
        layout = auto_detect_paper(self.paper_img)
        lines = build_layout_lines("第一段内容简短。\n第二段内容也很清晰。", layout, cfg, self.font, self.compact_font)
        self.assertEqual(lines[0].text, "王同学：")
        self.assertEqual(lines[0].indent, 0)
        self.assertEqual(lines[1].indent, 48)
        self.assertEqual(lines[2].indent, 48)
        self.assertEqual(lines[-2].align, "right")
        self.assertEqual(lines[-1].align, "right")

    def test_pagination_and_no_paginate_error(self) -> None:
        long_text = "\n".join([f"第{i}段：老师讲课生动有趣，结合AI案例深入浅出，启发我们积极思考与实践探索。" for i in range(1, 8)])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "long.png"
            saved = render_comment_to_files(long_text, out, RenderConfig(paginate=True))
            self.assertGreaterEqual(len(saved), 2)
            for p in saved:
                self.assertTrue(p.is_file())

            with self.assertRaises(ValueError):
                render_comment_to_files(long_text, out, RenderConfig(paginate=False))

    def test_realistic_mode_and_debug_overlay(self) -> None:
        cfg = RenderConfig(
            align_mode="rule",
            jitter=1.1,
            seed=123,
            debug_layout=True,
            header="张同学：",
            signature="陈老师",
        )
        imgs, layout = render_comment_images("学习认真负责，善于运用AI解决问题。", cfg)
        self.assertEqual(len(imgs), 1)
        self.assertEqual(imgs[0].size, (layout.width, layout.height))

    def test_utf8_bom_and_gb18030_batch_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            gbk_csv = tmp_dir / "students_gbk.csv"
            csv_content = "姓名,评语,落款\n赵敏,课堂表现非常出色，AI实验完成质量极高。,周老师\n张无忌,思维敏捷，乐于助人。,周老师\n"
            gbk_csv.write_bytes(csv_content.encode("gb18030"))

            out_dir = tmp_dir / "out"
            paths = render_batch_to_dir(gbk_csv, out_dir, RenderConfig(jitter=0.8))
            self.assertEqual(len(paths), 2)
            for p in paths:
                self.assertTrue(p.is_file())

    def test_cli_works_from_different_cwd_and_utf8_bom_txt(self) -> None:
        repo_root = DEFAULT_PAPER_PATH.parent.parent
        template_script = repo_root / "template.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bom_txt = tmp_dir / "bom_comment.txt"
            bom_txt.write_bytes("\ufeff老师教学认真负责，AI案例丰富。".encode("utf-8"))
            out_png = tmp_dir / "result.png"

            proc = subprocess.run(
                [sys.executable, str(template_script), "--text-file", str(bom_txt), "--output", str(out_png)],
                cwd=str(tmp_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(out_png.is_file())

    def test_web_studio_endpoints(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _StudioHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("尺素", html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/presets") as resp:
                self.assertEqual(resp.status, 200)
                presets = json.loads(resp.read().decode("utf-8"))
                self.assertGreaterEqual(len(presets["fonts"]), 5)
                self.assertGreaterEqual(len(presets["papers"]), 6)

            req_body = json.dumps(
                {
                    "text": "测试实时网页预览渲染AI能力。",
                    "font_preset": "qingping",
                    "paper_preset": "red-academy",
                    "jitter": 0.6,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/render",
                data=req_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(payload["pages"]), 1)
                self.assertTrue(payload["pages"][0].startswith("data:image/png;base64,"))
                self.assertEqual(payload["detected"]["band_count"], 9)
        finally:
            server.shutdown()
            server.server_close()

    def test_all_font_and_paper_presets_render_cleanly(self) -> None:
        fonts = available_font_presets()
        papers = available_paper_presets()
        self.assertEqual(len(fonts), len(FONT_PRESETS))
        self.assertEqual(len(papers), len(PAPER_PRESETS))
        for fp in fonts:
            cfg = RenderConfig(font_path=fp.path, align_mode="rule", jitter=0.6, stroke_warp=0.8)
            imgs, _ = render_comment_images("春风化雨，AI赋能创新2026。", cfg)
            self.assertEqual(len(imgs), 1)
        for pp in papers:
            cfg = RenderConfig(
                paper=pp.path,
                left=pp.default_left,
                right=pp.default_right,
                grid=pp.grid,
                align_mode="rule",
                jitter=0.5,
            )
            imgs, layout = render_comment_images("纸短情长，教学相长2026！", cfg)
            self.assertEqual(len(imgs), 1)
            expected_bands = pp.grid.rows if pp.grid is not None else 9
            self.assertEqual(layout.band_count, expected_bands)

    def test_grid_manuscript_ascii_pair_and_kinsoku(self) -> None:
        pages = build_grid_pages(
            "运用AI在2026年取得了优异成绩，继续加油！",
            DEFAULT_MANUSCRIPT_GRID,
            RenderConfig(first_line_indent=48, header="林同学：", signature="陈老师"),
        )
        self.assertEqual(len(pages), 1)
        texts = [c.text for c in pages[0]]
        self.assertIn("AI", texts)
        self.assertIn("20", texts)
        self.assertIn("26", texts)

    def test_photo_realism_scenes(self) -> None:
        base_imgs, _ = render_comment_images(
            "测试实拍透视光影与木桌纹理。",
            RenderConfig(jitter=0.9, stroke_warp=1.0),
        )
        flat = base_imgs[0]
        for scene in ("sunlit", "wood", "linen"):
            photo = apply_photo_realism(flat, scene=scene, strength=1.0, seed=77)
            self.assertGreater(photo.width, flat.width)
            self.assertGreater(photo.height, flat.height)


if __name__ == "__main__":
    unittest.main()
