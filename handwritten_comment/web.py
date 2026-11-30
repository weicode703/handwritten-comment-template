from __future__ import annotations

import base64
from dataclasses import replace
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import tempfile
import webbrowser
import zipfile
from PIL import Image

from .batch import load_batch_records, sanitize_filename
from .config import (
    DEFAULT_FONT_PATH,
    DEFAULT_PAPER_PATH,
    FONT_PRESETS,
    FONTS_DIR,
    PACKAGE_DIR,
    PAPER_PRESETS,
    PaperLayout,
    RenderConfig,
    available_font_presets,
    available_paper_presets,
)
from .detector import parse_rules_arg, resolve_paper_layout
from .renderer import render_comment_images, render_page_image

STUDIO_HTML_PATH = PACKAGE_DIR / "studio.html"
_UPLOADED_FONT_CACHE_DIR = Path(tempfile.gettempdir()) / "handwritten_comment_fonts"


def _resolve_uploaded_font(font_b64: str) -> Path:
    raw = base64.b64decode(font_b64)
    digest = hashlib.sha256(raw).hexdigest()[:20]
    _UPLOADED_FONT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached_file = _UPLOADED_FONT_CACHE_DIR / f"custom_{digest}.ttf"
    if not cached_file.is_file():
        cached_file.write_bytes(raw)
    return cached_file


def _build_config_and_paper(payload: dict) -> tuple[RenderConfig, Image.Image]:
    paper_b64 = payload.get("paper_base64")
    paper_preset_key = str(payload.get("paper_preset") or "classic")
    paper_preset = PAPER_PRESETS.get(paper_preset_key)

    left_val = payload.get("left")
    right_val = payload.get("right")
    grid_val = None

    if paper_b64:
        raw_bytes = base64.b64decode(paper_b64)
        paper_img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        paper_path = DEFAULT_PAPER_PATH
    else:
        paper_path = paper_preset.path if (paper_preset and paper_preset.path.is_file()) else DEFAULT_PAPER_PATH
        paper_img = Image.open(paper_path).convert("RGB")
        if paper_preset is not None:
            if left_val is None and paper_preset.default_left is not None:
                left_val = paper_preset.default_left
            if right_val is None and paper_preset.default_right is not None:
                right_val = paper_preset.default_right
            grid_val = paper_preset.grid

    font_b64 = payload.get("font_base64")
    font_preset_key = str(payload.get("font_preset") or "qingping")
    if font_b64:
        font_path = _resolve_uploaded_font(font_b64)
    else:
        fp = FONT_PRESETS.get(font_preset_key)
        font_path = fp.path if (fp and fp.path.is_file()) else DEFAULT_FONT_PATH

    rules = parse_rules_arg(str(payload.get("rules", "auto")))
    ink_raw = payload.get("ink", [49, 49, 49])
    base_adj = payload.get("baseline_adjust")
    seed_val = payload.get("seed")
    indent_val = payload.get("first_line_indent")
    fsize_val = payload.get("font_size")
    jitter_val = payload.get("jitter")
    warp_val = payload.get("stroke_warp")
    photo_scene_raw = str(payload.get("photo_scene") or "none")
    photo_scene = photo_scene_raw if photo_scene_raw in ("none", "sunlit", "wood", "linen") else "none"
    photo_strength_val = payload.get("photo_strength")

    config = RenderConfig(
        paper=paper_path,
        font_path=font_path,
        rules=rules,
        left=left_val,
        right=right_val,
        grid=grid_val,
        first_line_indent=48 if indent_val is None else int(indent_val),
        font_size=24 if fsize_val is None else int(fsize_val),
        baseline_adjust=2 if base_adj is None else int(base_adj),
        align_mode="rule" if payload.get("align_mode") == "rule" else "center",
        wrap_mode="manual" if payload.get("wrap_mode") == "manual" else "wrap",
        jitter=0.0 if jitter_val is None else float(jitter_val),
        stroke_warp=None if warp_val is None else float(warp_val),
        photo_scene=photo_scene,
        photo_strength=1.0 if photo_strength_val is None else float(photo_strength_val),
        seed=42 if seed_val is None else int(seed_val),
        ink=(int(ink_raw[0]), int(ink_raw[1]), int(ink_raw[2])),
        header=payload.get("header") or None,
        signature=payload.get("signature") or None,
        date=payload.get("date") or None,
        debug_layout=bool(payload.get("debug_layout", False)),
        preserve_blank_lines=bool(payload.get("preserve_blank_lines", False)),
        paginate=True,
    )
    return config, paper_img


def _resolve_layout_for_paper(paper_img: Image.Image, config: RenderConfig) -> PaperLayout:
    if config.grid is not None:
        w, h = paper_img.size
        return PaperLayout(
            width=w,
            height=h,
            rules=[],
            left=config.grid.x0,
            right=config.grid.x0 + config.grid.cols * config.grid.cell_w,
            auto_detected=False,
            grid=config.grid,
        )
    return resolve_paper_layout(paper_img, config)


class _StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, data: dict) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        clean_path = self.path.split("?")[0]
        if clean_path in ("/", "/index.html"):
            body = STUDIO_HTML_PATH.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif clean_path == "/api/presets":
            fonts = [
                {"key": f.key, "name": f.name, "subtitle": f.subtitle, "url": f"/fonts/{f.filename}"}
                for f in available_font_presets()
            ]
            papers = [
                {
                    "key": p.key,
                    "name": p.name,
                    "subtitle": p.subtitle,
                    "kind": p.kind,
                    "swatch_bg": p.swatch_bg,
                    "swatch_line": p.swatch_line,
                }
                for p in available_paper_presets()
            ]
            self._send_json(HTTPStatus.OK, {"fonts": fonts, "papers": papers})
        elif clean_path.startswith("/fonts/"):
            fname = Path(clean_path).name
            fpath = (FONTS_DIR / fname).resolve()
            if fpath.parent == FONTS_DIR.resolve() and fpath.is_file():
                data = fpath.read_bytes()
                mime = "font/otf" if fpath.suffix.lower() == ".otf" else "font/ttf"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_error(HTTPStatus.NOT_FOUND)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
            if self.path == "/api/render":
                config, paper_img = _build_config_and_paper(payload)
                layout = _resolve_layout_for_paper(paper_img, config)
                raw_text = str(payload.get("text", ""))
                if not raw_text.strip() and not (config.header or config.signature or config.date):
                    images = [render_page_image(paper_img, [], layout, config, page_index=0)]
                else:
                    images, _ = render_comment_images(
                        raw_text,
                        config,
                        cached_paper=paper_img,
                        cached_layout=layout,
                    )
                encoded_pages: list[str] = []
                for img in images:
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                    encoded_pages.append(f"data:image/png;base64,{b64}")

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "pages": encoded_pages,
                        "detected": {
                            "width": layout.width,
                            "height": layout.height,
                            "rules": layout.rules,
                            "left": layout.left,
                            "right": layout.right,
                            "band_count": layout.band_count,
                            "kind": "grid" if layout.grid is not None else "ruled",
                            "grid_cols": layout.grid.cols if layout.grid is not None else None,
                        },
                    },
                )
            elif self.path == "/api/batch-zip":
                config, paper_img = _build_config_and_paper(payload)
                layout = _resolve_layout_for_paper(paper_img, config)
                csv_text = str(payload.get("csv_text", "")).strip()
                if not csv_text:
                    raise ValueError("CSV 内容不能为空")

                with tempfile.NamedTemporaryFile("w", suffix=".csv", encoding="utf-8", delete=False) as tmp:
                    tmp.write(csv_text)
                    tmp_path = Path(tmp.name)
                try:
                    records = load_batch_records(tmp_path)
                finally:
                    tmp_path.unlink(missing_ok=True)

                zip_buf = io.BytesIO()
                with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    for idx, rec in enumerate(records):
                        hdr = rec.header or (f"{rec.name}同学：" if rec.name else config.header)
                        item_cfg = replace(
                            config,
                            header=hdr,
                            signature=rec.signature or config.signature,
                            date=rec.date or config.date,
                            seed=(config.seed + idx * 131) if config.seed is not None else None,
                        )
                        imgs, _ = render_comment_images(
                            rec.comment,
                            item_cfg,
                            cached_paper=paper_img,
                            cached_layout=layout,
                        )
                        stem = sanitize_filename(rec.filename or f"{idx + 1:03d}_{rec.name}")
                        for p_idx, im in enumerate(imgs, start=1):
                            im_buf = io.BytesIO()
                            im.save(im_buf, format="PNG")
                            arcname = f"{stem}.png" if len(imgs) == 1 else f"{stem}_p{p_idx}.png"
                            zf.writestr(arcname, im_buf.getvalue())

                zip_bytes = zip_buf.getvalue()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="handwritten_comments.zip"')
                self.send_header("Content-Length", str(len(zip_bytes)))
                self.end_headers()
                self.wfile.write(zip_bytes)
            else:
                self.send_error(HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def serve_web_studio(host: str = "127.0.0.1", port: int = 7860, *, open_browser: bool = True) -> None:
    url = f"http://{host}:{port}"
    server = ThreadingHTTPServer((host, port), _StudioHandler)
    print(f"尺素 · 手写信笺与实拍笔记工坊已启动: {url} (按 Ctrl+C 停止)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
    finally:
        server.server_close()
