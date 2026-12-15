#!/usr/bin/env python3
"""证据块风格统一：把从视频里裁出来的真实截图，处理成和封面背景同一套画风。

两种模式：
  ai    用 SenseNova U1-Pro /images/edits 把截图重绘成风格包的水彩/水墨画风
        （要求逐字保留原文、不加字、不删字）；失败或文字崩了用 local 兜底
  local 纯本地：按风格包主题色做暖调 + 纸纹 + 墨色描边，文字 100% 不动

用法：
  python3 tools/evidence_style.py --input evidence_3x4.png --style ghibli --mode ai --out styled_3x4.png
"""
import argparse, base64, io, json, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import sn_api  # noqa: E402
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps


def style_doc(style):
    p = SKILL / "styles" / style / "style.json"
    return json.loads(p.read_text()) if p.exists() else {}


def theme(style):
    d = style_doc(style)
    t = d.get("theme") or {}
    return {"ink": t.get("ink", "#201C18"), "board_fill": t.get("board_fill", "#FFFCF5"),
            "line": t.get("board_line", "#D9CCB4")}


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _size64(w, h, max_side=1280):
    """按原比例取 64 的倍数，最长边不超过 max_side。"""
    if w >= h:
        W = min(max_side, max(64, round(w / 64) * 64))
        H = max(64, round(W * h / w / 64) * 64)
    else:
        H = min(max_side, max(64, round(h / 64) * 64))
        W = max(64, round(H * w / h / 64) * 64)
    return W, H


def ai_prompt(style):
    d = style_doc(style)
    p = d.get("prompt") or {}
    lineage = p.get("lineage", "")
    material = p.get("material", "")
    head = "Restyle this UI screenshot into a single hand-painted illustration that matches a video cover background."
    style_line = ", ".join(x for x in (lineage, material) if x) or "hand-painted watercolor, paper grain, thin ink linework"
    return (f"{head} Style: {style_line}. "
            "CRITICAL — keep every text line character-for-character identical to the source: copy the exact "
            "Chinese glyphs, numbers and punctuation; never paraphrase, translate, correct, shorten or re-type "
            "any label. Keep the same layout, boxes, arrows and line breaks. "
            "Do not add any new text, icons, labels, scenery, sky, trees, clouds, people or decorations — "
            "keep the background inside this panel a plain pale paper card. "
            "Apply only the painting style: warm muted watercolor palette, visible paper grain, thin ink "
            "outlines, soft lighting. Front-facing flat view, no perspective warp, no watermark.")


def _post_edits(prompt, image: Image.Image, timeout=300):
    buf = io.BytesIO(); image.convert("RGB").save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    payload = {"model": sn_api.IMAGE_MODEL, "prompt": prompt,
               "images": [{"image_url": "data:image/png;base64," + b64}]}
    key = sn_api.api_key()
    req = urllib.request.Request(
        "https://token.sensetime.com/api/v1/images/edits",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode())
    url = d["data"][0]["url"]
    raw = urllib.request.urlopen(url, timeout=180).read()
    return Image.open(io.BytesIO(raw)).convert("RGB")


def local_style(img: Image.Image, style: str) -> Image.Image:
    """本地风格统一：暖调 + 降饱和 + 纸纹 + 墨色描边。文字保持原样。"""
    im = img.convert("RGB")
    th = theme(style)
    # 1) 与风格包白板同色系的暖调薄罩
    cream = Image.new("RGB", im.size, _hex(th["board_fill"]))
    im = Image.blend(im, cream, 0.10)
    # 2) 略降饱和，避免高饱和 UI 色跳出画面
    im = ImageEnhance.Color(im).enhance(0.86)
    im = ImageEnhance.Contrast(im).enhance(1.02)
    # 3) 纸纹：用风格包背景的高频细节，低频压掉
    bg = SKILL / "styles" / style / "bg-3x4.png"
    if bg.exists():
        tex = Image.open(bg).convert("L").resize(im.size, Image.LANCZOS)
        tex = tex.filter(ImageFilter.GaussianBlur(1.2))
        tex = ImageOps.autocontrast(tex).point(lambda v: 128 + (v - 128) * 0.35)
        grain = Image.merge("RGB", (tex, tex, tex))
        im = Image.blend(im, grain, 0.06)
    # 4) 墨色细描边
    im = im.convert("RGBA")
    d = ImageDraw.Draw(im)
    ink = _hex(th["ink"]) + (90,)
    d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=int(min(im.size) * 0.035),
                        outline=ink, width=max(2, int(min(im.size) * 0.008)))
    return im.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--style", default="ghibli")
    ap.add_argument("--mode", choices=["ai", "local", "off"], default="ai")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()
    src = Image.open(a.input).convert("RGB")
    if a.mode == "off":
        src.save(a.out); print(f"off -> {a.out}"); return 0
    if a.mode == "ai":
        try:
            out = _post_edits(ai_prompt(a.style), src, a.timeout)
            out.save(a.out)
            print(f"ai -> {a.out} {out.size}")
            return 0
        except Exception as e:
            print(f"[warn] U1 重绘失败：{type(e).__name__} {e}；改用本地风格统一", file=sys.stderr)
    out = local_style(src, a.style)
    out.save(a.out)
    print(f"local -> {a.out} {out.size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
