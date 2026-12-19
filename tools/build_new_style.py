#!/usr/bin/env python3
"""新增风格包：按宫崎骏那套的结构 1:1 建一套新的（bg×3 + portrait + font + style.json + sample）。

用法：
  python3 tools/build_new_style.py --name vangogh
  python3 tools/build_new_style.py --name gallery --portrait-only

产出目录结构与 styles/ghibli 完全一致：
  styles/<name>/bg-4x3.png  bg-3x4.png  bg-16x9.png
  styles/<name>/portrait.png（透明）
  styles/<name>/font.ttf
  styles/<name>/style.json
  styles/<name>/sample.png（用 ghibli 那套内容渲染一张）
"""
import argparse, base64, io, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
API = "https://token.sensetime.com/api/v1"
MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")
SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}
PHOTO_CANDIDATES = [
    "/Users/jacob/Desktop/Jacob-自媒体/已发布|OPC工作台-2026-12-13/05_过程素材/02_人像与抠图/原始照片.jpg",
]

PACKS = {
    "vangogh": {
        "name": "梵高 · 厚涂油画",
        "positioning": "厚涂笔触、漩涡状纹理、浓烈饱和（明黄/钴蓝/赭红），自然景物主题",
        "best_for": ["情绪", "故事", "观念", "叙事"],
        "prompt": {
            "lineage": "Van Gogh style oil painting, thick impasto brushstrokes, swirling turbulent sky",
            "light_color": "strong golden light, glowing halo around the sun and moon, deep cobalt #1F4E9C, "
                           "viridian #2E6B5A, ochre #C98B2E, warm wheat #D9B44A, night crimson #8C3B2E",
            "material": "visible impasto ridges, swirling directional strokes, bold contour lines, "
                        "high saturation, painterly movement",
            "composition": "upper-left kept calm and open for the two-line title; lower third a rolling "
                           "sunlit field with cypress trees on the RIGHT edge as a standing ground; "
                           "one swirling sky mass upper right",
            "negatives": "no people, no text, no watermark, no photo realism, no flat vector shapes, "
                         "no dark muddy foreground behind the title zone",
        },
        "portrait_prompt": "Repaint this photo as a Van Gogh style oil portrait of the same person: short black "
                           "hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right "
                           "hand in a peace sign, upper body facing the camera, thick impasto brushstrokes, "
                           "swirling directional strokes, bold dark outlines, saturated cobalt/viridian/ochre "
                           "BACKGROUND RULE: solid uniform pure white #FFFFFF background, no paper grain / wash / gradient / vignette / shadow / splash / splatter / bleed outside the figure; the silhouette meets the white on a crisp hard edge, every stroke and texture lives strictly inside the body. Plain pure white background, no scenery, no text.",
    },
    "gallery": {
        "name": "明亮画廊 · 杂志浅底",
        "positioning": "对齐 oil-cover 的封面底色：暖瓷白纸感 + 极细微网格 + 低饱和亮色水彩雾气；通透明亮不灰暗",
        "best_for": ["评测", "工具", "方法", "产品"],
        "prompt": {
            "lineage": "bright airy fine-art gallery editorial background, light paper surface with soft abstract watercolor mist",
            "light_color": "soft diffused daylight; base warm porcelain white #FAF8F5 with cream #F6F1E7, "
                           "one pale mist-celadon #DAE8E2 wash and one pale warm sand #F4E4CE wash, all airy and bright",
            "material": "subtle tactile gallery paper grain, an ultra-fine architectural micro-grid barely visible, "
                        "delicate soft-edged watercolor mist washes with no hard borders",
            "composition": "upper-left half stays almost plain pale for a two-line black title; "
                           "a gentle pale warm-sand wash blooms along the bottom and the RIGHT edge as a soft standing "
                           "ground for a composited figure; mist washes cover 30-45% of the canvas, edges only",
            "negatives": "no dark tones, no gray murk, no heavy shadows, no people, no text, no watermark, "
                         "no photographic realism, no saturated neon, no dark mass behind the title zone",
        },
        "portrait_prompt": "Repaint this photo as a bright clean watercolor illustration portrait of the same person: "
                           "short black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, "
                           "right hand in a peace sign, upper body facing the camera. Light airy pastel palette on a "
                           "warm cream ground, soft watercolor edges, visible paper grain, thin ink contour only where "
                           "it helps, BRIGHT and fresh — no dark gray tones, no photographic skin texture, no heavy "
                           "BACKGROUND RULE: solid uniform pure white #FFFFFF background, no paper grain / wash / gradient / vignette / shadow / splash / splatter / bleed outside the figure; the silhouette meets the white on a crisp hard edge, every stroke and texture lives strictly inside the body. Plain pure white background, no scenery, no text.",
    },
}


def api_key():
    k = os.environ.get("SENSITIME_API_KEY") or os.environ.get("SENSETIME_API_KEY")
    if k:
        return k.strip()
    p = Path.home() / ".config" / "jacob-cover" / "keys.json"
    if p.exists():
        try:
            return str((json.loads(p.read_text(encoding="utf-8")) or {}).get("SENSITIME_API_KEY") or "")
        except Exception:
            pass
    raise SystemExit("缺 SENSITIME_API_KEY")


def post(path, payload, key, timeout=300):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def download(url, out):
    raw = urllib.request.urlopen(url, timeout=180).read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print(f"    -> {out} {im.size}")


def bg_prompt(pack, aspect):
    p = pack["prompt"]
    layout = {
        "4x3": "exact 4:3 horizontal canvas. The top 40% and the LEFT half stay calm and pale: a two-line "
               "black title sits there. Keep all power in the RIGHT third and the bottom strip, with a "
               "solid standing edge at the bottom right.",
        "3x4": "exact 3:4 vertical canvas. The top 32% stays calm and pale for a two-line title; the middle "
               "is quiet; interest sits in the lower third and along the RIGHT edge, with a solid standing "
               "edge at the bottom right where a figure stands.",
        "16x9": "exact 16:9 wide canvas. The LEFT half stays calm and pale for the title column; all interest "
                "sits in the RIGHT half and along the bottom, with a solid standing edge at the bottom right.",
    }[aspect]
    return (f"A single clean background plate for a video cover. {layout} "
            f"{p['lineage']}. {p['light_color']}. {p['material']}. {p['composition']}. "
            "Absolutely no typography, no letters, no logo, no person, no frame, no panel, no window, "
            "no white card, no floating elements; this is only the empty backdrop. "
            f"{p['negatives']}.")


def make_bg(name, pack, key, force=False):
    d = STYLES / name
    for aspect, (W, H) in SIZES.items():
        out = d / f"bg-{aspect}.png"
        if out.exists() and not force:
            print(f"  [skip] {out.name}")
            continue
        for attempt in range(2):
            try:
                r = post("/images/generations",
                         {"model": MODEL, "prompt": bg_prompt(pack, aspect), "size": f"{W}x{H}"}, key)
                download(r["data"][0]["url"], out)
                break
            except Exception as e:
                print(f"  [warn] {aspect} 第 {attempt+1} 次失败：{type(e).__name__} {e}")
                time.sleep(6)


def cut_white(src, dst, tol=242):
    """本地抠像：取四角平均背景色，泛洪删掉与边界连通的同色区（可处理米白/奶油底），再内缩羽化去白边。"""
    import numpy as np
    from collections import deque
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    H, W = a.shape[:2]
    k = max(4, int(min(W, H) * 0.06))
    corners = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
                              a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    near = np.abs(a - bg).sum(axis=2) <= 34
    vis = np.zeros((H, W), dtype=bool)
    dq = deque()
    for x in range(W):
        for y in (0, H - 1):
            if near[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if near[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and near[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True; dq.append((ny, nx))
    alpha = np.where(vis, 0, 255).astype(np.uint8)
    am = Image.fromarray(alpha).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.6))
    out = im.convert("RGBA")
    out.putalpha(am)
    bbox = out.getchannel("A").getbbox()
    if bbox:
        out = out.crop(bbox)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)
    print("    -> %s %s  bg=%s" % (dst, out.size, tuple(int(v) for v in bg)))

def make_portrait(name, pack, key, force=False):
    d = STYLES / name
    raw = d / "_portrait_raw.png"
    final = d / "portrait.png"
    if final.exists() and not force:
        print("  [skip] portrait.png")
        return
    photo = next((Path(p) for p in PHOTO_CANDIDATES if Path(p).exists()), None)
    if photo is None:
        raise SystemExit("找不到原始照片")
    im = Image.open(photo).convert("RGB")
    im.thumbnail((768, 1024), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    W = (im.width // 64) * 64 or 704
    H = (im.height // 64) * 64 or 960
    r = post("/images/edits", {"model": MODEL, "prompt": pack["portrait_prompt"],
                               "size": f"{W}x{H}", "images": [{"image_url": uri}]}, key)
    download(r["data"][0]["url"], raw)
    rembg = Path("/tmp/segvenv/bin/python")
    if rembg.exists() and os.environ.get("REMBG_OK") == "1":
        subprocess.run([str(rembg), "-c",
                        "import sys;from rembg import remove;from PIL import Image;"
                        f"i=Image.open(r'{raw}');o=remove(i);o.save(r'{final}')"], check=True)
        print(f"    -> {final}（rembg 抠像）")
    else:
        cut_white(raw, final)


def make_meta(name, pack):
    d = STYLES / name
    d.mkdir(parents=True, exist_ok=True)
    tpl = STYLES / "ghibli"
    if not (d / "font.ttf").exists() and (tpl / "font.ttf").exists():
        shutil.copy2(tpl / "font.ttf", d / "font.ttf")
    doc = {"name": pack["name"], "positioning": pack["positioning"], "best_for": pack["best_for"],
           "font": "楷体（霞鹜文楷 Medium）", "prompt": pack["prompt"],
           "portrait": {"method": "原照片图生图转该风格 + rembg 抠像", "prompt": pack["portrait_prompt"]},
           "theme": {"ink": "#1A1712",
                     "ink2": "#5A5248",
                     "cream": "#F3EDDF",
                     "accent": "#6E9E8B",
                     "board_fill": "#FBF6EA",
                     "board_line": "#DDD2BC",
                     "board_head": "#F4ECDA",
                     "board_text": "#4A4238",
                     "board_num": "#8E7A5C",
                     "board_sub": "#6E6455",
                     "board_rowline": "#DED2BA",
                     "board_dots": ["#C9BCA4", "#C9BCA4", "#C9BCA4"],
                     "veil": None}}
    out = d / "style.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"    -> {out}")


def sample(name):
    """用同一套内容渲染一张 sample.png，给风格板用。"""
    cfg = {"layout": "editorial", "style": name,
           "title": ["风格样例", "一句话观点"],
           "board": {"type": "card", "header": "示例 · 内容工作流", "hero": "先梳理流程",
                     "flow": ["选题", "脚本", "拍摄", "成品"]},
           "portrait": {"scale": 0.36},
           "aspects": ["3x4"], "output_dir": "/tmp/style-sample"}
    p = Path("/tmp") / f"{name}-sample.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    subprocess.run([sys.executable, str(SKILL / "layout.py"), str(p)], check=True)
    src = Path("/tmp/style-sample") / "正式封面_3x4.png"
    if src.exists():
        shutil.copy2(src, STYLES / name / "sample.png")
        print(f"    -> {STYLES/name/'sample.png'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, choices=list(PACKS))
    ap.add_argument("--portrait-only", action="store_true")
    ap.add_argument("--recut", action="store_true")
    ap.add_argument("--bg-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    pack = PACKS[a.name]
    key = api_key()
    make_meta(a.name, pack)
    if a.recut:
        import portrait_cutout
        portrait_cutout.cut(STYLES / a.name / "_portrait_raw.png",
                            STYLES / a.name / "portrait.png", 34)
        sample(a.name)
        return
    if not a.portrait_only:
        make_bg(a.name, pack, key, a.force)
    if not a.bg_only:
        make_portrait(a.name, pack, key, a.force)
    sample(a.name)
    print("done", a.name)


if __name__ == "__main__":
    main()
