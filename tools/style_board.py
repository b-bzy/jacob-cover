#!/usr/bin/env python3
"""把 styles/*/sample.png 拼成一张四宫格，供 Ask-gate 提问前放给用户看。

ask_user_question 只能给文字选项，所以先出这张图，再问。

用法：
  python3 tools/style_board.py                 # 默认 2x2
  python3 tools/style_board.py --out /tmp/x.png --cols 2 --cell 980
"""
import argparse, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
FONT = SKILL / "styles" / "ghibli" / "font.ttf"


ORDER = ["ghibli", "anime", "claymation", "futurism", "guochao", "gallery", "vangogh", "vaporwave",
         "porcelain", "pixel", "lowpoly", "chibi"]


def load_packs():
    packs = []
    for d in sorted((SKILL / "styles").iterdir(),
                    key=lambda x: (ORDER.index(x.name) if x.name in ORDER else 99, x.name)):
        if not d.is_dir() or not (d / "sample.png").exists():
            continue
        doc = {}
        sj = d / "style.json"
        if sj.exists():
            try:
                doc = json.loads(sj.read_text())
            except Exception:
                doc = {}
        packs.append({"pack": d.name, "dir": d,
                      "name": doc.get("name", d.name),
                      "positioning": doc.get("positioning", ""),
                      "font": doc.get("font", ""),
                      "best_for": doc.get("best_for", [])})
    return packs


def _wrap(d, text, f, maxw, max_lines=2):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) <= maxw:
            cur += ch
        else:
            lines.append(cur); cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def board(packs, cols=2, cell=980, out=Path("/tmp/style-board.png")):
    label_h, head, gap, margin = 150, 172, 78, 56
    rows = (len(packs) + cols - 1) // cols
    W = margin * 2 + cols * cell + (cols - 1) * gap
    H = head + margin + rows * (label_h + cell) + (rows - 1) * gap + margin
    page = Image.new("RGB", (W, H), (243, 240, 232))
    d = ImageDraw.Draw(page)

    f_h1 = ImageFont.truetype(str(FONT), 46)
    f_h2 = ImageFont.truetype(str(FONT), 22)
    f_nm = ImageFont.truetype(str(FONT), 38)
    f_ds = ImageFont.truetype(str(FONT), 22)
    f_ft = ImageFont.truetype(str(FONT), 17)

    d.text((margin, 42), f"封面风格 · 内置 {len(packs)} 款", font=f_h1, fill=(28, 26, 22))
    d.text((margin, 104), "每款一张真实示例封面（同一套标题/白板/人像，只换风格包）· 选一个我就按它出三画幅",
           font=f_h2, fill=(96, 90, 82))
    d.line([(margin, head - 10), (W - margin, head - 10)], fill=(198, 190, 176), width=2)

    for i, p in enumerate(packs):
        r, c = divmod(i, cols)
        x = margin + c * (cell + gap)
        y = head + margin + r * (label_h + cell + gap)
        d.text((x + 2, y), f"{i + 1:02d}  {p['name']}", font=f_nm, fill=(26, 24, 20))
        yy = y + 50
        if p["positioning"]:
            for ln in _wrap(d, p["positioning"], f_ds, cell - 8):
                d.text((x + 2, yy), ln, font=f_ds, fill=(104, 98, 88)); yy += 28
        if p["font"]:
            d.text((x + 2, yy + 4), f"字体 · {p['font']}　包名 · {p['pack']}", font=f_ft,
                   fill=(140, 132, 120))
        im = Image.open(p["dir"] / "sample.png").convert("RGB")
        im.thumbnail((cell, cell), Image.LANCZOS)
        ox = x + (cell - im.width) // 2
        page.paste(im, (ox, y + label_h))
        d.rectangle([ox, y + label_h, ox + im.width - 1, y + label_h + im.height - 1],
                    outline=(208, 200, 186), width=2)
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    return out, page.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/style-board.png")
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--cell", type=int, default=980)
    a = ap.parse_args()
    packs = load_packs()
    if not packs:
        print("没有找到 styles/*/sample.png —— 先给每个风格包放一张示例图")
        raise SystemExit(3)
    out, size = board(packs, a.cols, a.cell, Path(a.out))
    print(f"{len(packs)} 个风格 → {out}  {size[0]}x{size[1]}")
    for i, p in enumerate(packs, 1):
        print(f"  {i}. {p['pack']:10s} {p['name']}  （{p['font']}）")


if __name__ == "__main__":
    main()
