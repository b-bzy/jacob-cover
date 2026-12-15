#!/usr/bin/env python3
"""把同一条视频内容按多个风格包渲染，并拼成对比图。

用法：
  python3 preview_styles.py <config.json> [--styles ghibli,ink,lineart,editorial]
                            [--aspects 4x3] [--out 目录]
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import layout as L

LABELS = {
    "ghibli": ("①", "宫崎骏 · 水彩田园", "水彩赛璐璐 · 天空留白 · 团树"),
    "ink":    ("②", "国风水墨淡彩", "宣纸 · 淡墨远山 · 极薄设色"),
}
LABEL_FONT = Path("/Users/jacob/Desktop/Jacob-自媒体/skills/jacob-cover/styles/ghibli/font.ttf")


def render_bg(style, aspect):
    """只出背景层（含 veil），用来判断配色本身对不对。"""
    W, H = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}[aspect]
    L.apply_theme(L.STYLE / style)
    return L.bg(L.STYLE / style, W, H, aspect).convert("RGB")


def render(cfg, style, aspect):
    c = dict(cfg)
    c["style"] = style
    img = L.build(c, aspect)
    if aspect == "16x9":
        img = img.resize((1280, 720), Image.LANCZOS)
    return img


def sheet(panels, cfg, aspect, out_path):
    """panels: [(style, Image)]，两列，带风格标签和页眉。"""
    PW, PH = panels[0][1].size
    G, M = 36, 56
    LABEL_H = 104
    COLS = 2
    rows = (len(panels) + COLS - 1) // COLS
    HEAD = 168
    W = M * 2 + COLS * PW + (COLS - 1) * G
    H = HEAD + M + rows * (LABEL_H + PH) + (rows - 1) * G
    page = Image.new("RGB", (W, H), (243, 240, 233))
    d = ImageDraw.Draw(page)

    f_h1 = ImageFont.truetype(str(LABEL_FONT), 46)
    f_h2 = ImageFont.truetype(str(LABEL_FONT), 22)
    f_nm = ImageFont.truetype(str(LABEL_FONT), 40)
    f_ds = ImageFont.truetype(str(LABEL_FONT), 23)
    f_ft = ImageFont.truetype(str(LABEL_FONT), 18)

    t = " ".join(cfg["title"])
    d.text((M, 46), "封面风格对比 · 同一标题 / 白板 / 人像", font=f_h1, fill=(28, 26, 22))
    d.text((M, 108), f"{t}     ·     jacob-cover 引擎 · {aspect} · "
                     f"{PW}×{PH}     ·     标题两行锁定原文，仅换风格包",
           font=f_h2, fill=(96, 90, 82))
    d.line([(M, HEAD - 12), (W - M, HEAD - 12)], fill=(198, 190, 176), width=2)

    for i, (style, im) in enumerate(panels):
        r, c = divmod(i, COLS)
        x = M + c * (PW + G)
        y = HEAD + M + r * (LABEL_H + PH + G)
        num, name, desc = LABELS.get(style, ("", style, ""))
        d.text((x + 2, y + 2), f"{num} {name}", font=f_nm, fill=(26, 24, 20))
        node = d.textlength(f"{num} {name}", font=f_nm)
        d.text((x + 12 + node, y + 14), desc, font=f_ds, fill=(104, 98, 88))
        sj = L.STYLE / style / "style.json"
        doc = json.loads(sj.read_text()) if sj.exists() else {}
        if doc.get("font"):
            d.text((x + 2, y + 58), f"字体 · {doc['font']}", font=f_ft, fill=(140, 132, 120))
        page.paste(im, (x, y + LABEL_H))
        d.rectangle([x, y + LABEL_H, x + PW - 1, y + LABEL_H + PH - 1],
                    outline=(210, 202, 188), width=2)
    page.save(out_path)
    return page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--styles", default="ghibli,ink")
    ap.add_argument("--aspects", default="4x3")
    ap.add_argument("--out", default="/tmp/style-preview")
    ap.add_argument("--bg-only", action="store_true", help="只出背景层")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    styles = [s for s in a.styles.split(",") if s]
    for aspect in a.aspects.split(","):
        panels = []
        for st in styles:
            im = render_bg(st, aspect) if a.bg_only else render(cfg, st, aspect)
            im.save(out / (f"bg-{aspect}-{st}.png" if a.bg_only else f"{aspect}-{st}.png"))
            print(f"  {aspect} {st} {im.size}")
            panels.append((st, im))
        name = f"背景层-{aspect}.png" if a.bg_only else f"对比图-{aspect}.png"
        sh = sheet(panels, cfg, aspect, out / name)
        print(f"对比图：{out / f'对比图-{aspect}.png'} {sh.size}")


if __name__ == "__main__":
    main()
