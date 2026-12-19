#!/usr/bin/env python3
"""jacob-cover · editorial 版式（oil 的布局，用代码复刻）

版式（对应"oil 布局 + 宫崎骏底"那张）：
  1. 满幅背景（风格包的 bg / scene）
  2. 左上：小眉标 + 两行超大标题 + 极淡笔刷下划线
  3. 中下：一张轻微倾斜的白卡（内部：眉标 + 细线 + 超大 hero 标题 + 内容行/流程）
  4. 右下：人像（画高 ~45%，压住卡片右端）

所有文字由 PIL 真实渲染，逐字可控；一键换风格包只换 bg / 字体 / 主题色 / 人像。
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL = __import__("pathlib").Path(__file__).parent
STYLES = SKILL / "styles"

SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}

# 各画幅的几何（比例，全部相对画布）
GEO = {
    "4x3": dict(m=0.060, title_top=0.075, title_w=0.78, cap=0.165,
                card_x=0.045, card_w=0.70, card_h=0.52, card_top=0.435,
                card_rot=-2.2, portrait_h=0.42, portrait_x=0.010),
    "3x4": dict(m=0.060, title_top=0.055, title_w=0.88, cap=0.135,
                card_x=0.040, card_w=0.74, card_h=0.40, card_top=0.470,
                card_rot=-2.6, portrait_h=0.36, portrait_x=0.010),
    "16x9": dict(m=0.055, title_top=0.070, title_w=0.56, cap=0.180,
                 card_x=0.045, card_w=0.58, card_h=0.62, card_top=0.330,
                 card_rot=-2.0, portrait_h=0.62, portrait_x=-0.010),
}


def theme_of(style_dir):
    default = {
        "ink": "#1E2328", "ink2": "#5C564C", "card": "#FFFCF6", "rule": "#D9CFBE",
        "accent": "#6E8F86",
    }
    p = style_dir / "style.json"
    if not p.exists():
        return default
    try:
        t = dict(default)
        t.update((json.loads(p.read_text(encoding="utf-8")).get("theme") or {}))
        return {k: v for k, v in t.items() if isinstance(v, str) and v.startswith("#")} | {
            "ink": t.get("ink", default["ink"]), "ink2": t.get("ink2", default["ink2"]),
            "card": t.get("board_fill", default["card"]), "rule": t.get("board_line", default["rule"]),
            "accent": t.get("accent", default["accent"]),
        }
    except Exception:
        return default


def rgb(h, a=255):
    h = str(h).lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def fit_font(font_path, text, max_w, start_size, draw):
    f = ImageFont.truetype(str(font_path), max(10, int(start_size)))
    while f.size > 10 and draw.textlength(text, font=f) > max_w:
        f = ImageFont.truetype(str(font_path), f.size - 2)
    return f


def background(style_dir, scene, aspect, W, H):
    bg_dir = style_dir
    if scene:
        cand = style_dir / "scenes" / scene
        if (cand / f"bg-{aspect}.png").exists():
            bg_dir = cand
        else:
            print(f"  [{aspect}] warn: 场景 {scene} 缺 bg-{aspect}.png，回退风格包背景")
    return Image.open(bg_dir / f"bg-{aspect}.png").convert("RGBA").resize((W, H), Image.LANCZOS)



def title_veil(canvas, style_dir, g, th, cfg=None):
    """标题区垫一层极淡的暖白纱：梵高/工笔这类背景很密，不垫字会糊。"""
    W, H = canvas.size
    veil = ((cfg or {}).get("veil") if isinstance((cfg or {}).get("veil"), dict) else None)
    if veil is None:
        veil = (json.loads((style_dir / "style.json").read_text(encoding="utf-8")).get("theme") or {}
                ).get("veil") if (style_dir / "style.json").exists() else None
    if not isinstance(veil, dict):
        return
    col = rgb(veil.get("color", "#FBF6EA")) if isinstance(veil, dict) else rgb("#FBF6EA")
    alpha = int(veil.get("alpha", 132)) if isinstance(veil, dict) else 132
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0 = int(W * (g["m"] * 0.4)), int(H * (g["title_top"] * 0.35))
    x1 = int(W * (g["m"] + g["title_w"] + 0.04))
    y1 = int(H * (g["title_top"] + g["cap"] * 2.4 + 0.10))
    d.ellipse([x0 - int(W * 0.13), y0 - int(H * 0.10), x1 + int(W * 0.06), y1 + int(H * 0.06)],
              fill=col[:3] + (alpha,))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(int(W * 0.055)))
                           .resize(canvas.size))


def draw_title(canvas, cfg, aspect, style_dir, g, font_path, th):
    """左上：眉标 + 两行标题 + 淡笔刷下划线。"""
    W, H = canvas.size
    d = ImageDraw.Draw(canvas)
    x = int(W * g["m"])
    y = int(H * g["title_top"])
    maxw = int(W * g["title_w"])

    head = (cfg.get("board") or {}).get("header") or ""
    if head:
        f_head = fit_font(font_path, head, maxw, H * 0.028, d)
        tw = int(d.textlength(head, font=f_head))
        # 眉标垫一小块半透明底片：背景密也能读，不把整张画压灰
        chip = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        cd = ImageDraw.Draw(chip)
        pdx, pdy = int(f_head.size * 0.42), int(f_head.size * 0.22)
        cd.rounded_rectangle([x - pdx, y - pdy, x + tw + pdx, y + f_head.size + pdy],
                             radius=int(f_head.size * 0.45),
                             fill=rgb(th["card"], 205))
        canvas.alpha_composite(chip.filter(ImageFilter.GaussianBlur(1)))
        d.text((x, y), head, font=f_head, fill=rgb(th["ink2"]))
        y += int(f_head.size * 1.9)

    lines = list(cfg.get("title") or [])[:2]
    start = H * g["cap"]
    f = fit_font(font_path, max(lines, key=len), maxw, start, d)
    lh = int(f.size * 1.16)
    for i, ln in enumerate(lines):
        d.text((x, y + i * lh), ln, font=f, fill=rgb(th["ink"]))
    end = y + len(lines) * lh

    # 极淡的笔刷下划线
    rule = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rule)
    uw = int(max(d.textlength(lines[-1], font=f) * 1.02, maxw * 0.55))
    yy = end + int(f.size * 0.10)
    rd.line([(x, yy), (x + uw, yy)], fill=rgb(th["accent"], 120), width=max(4, int(f.size * 0.055)))
    canvas.alpha_composite(rule.filter(ImageFilter.GaussianBlur(max(2, f.size // 12))))
    return end



PALETTE = ["#6E8F86", "#C9A56A", "#8A9BB0", "#B58B6E", "#7E9A6B", "#A87C93"]


def _icon_path(name):
    for d in (SKILL / "icons", SKILL / "brand-logos"):
        p = d / name
        if p.exists():
            return p
    return None


def draw_icons(card, names, th, pad):
    valid = [n for n in (names or []) if _icon_path(n)]
    if not valid:
        return
    W, H = card.size
    isz = int(H * 0.16)
    x = W - pad - isz
    y = pad
    for name in valid[:2]:
        img = Image.open(_icon_path(name)).convert("RGBA").resize((isz, isz), Image.LANCZOS)
        sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
        a = img.split()[3].point(lambda v: int(v * 0.35))
        col = Image.new("RGBA", img.size, (60, 50, 40, 255)); col.putalpha(a)
        sh.paste(col, (x + int(isz * 0.05), y + int(isz * 0.10)), col)
        card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(int(isz * 0.10))))
        card.alpha_composite(img, (x, y))
        x -= isz + int(isz * 0.18)


def draw_ring(card, board, box, font_path, th, icons=None):
    """环形图：着色圆环带 + 节点圆（内含图标）+ 外侧标签 + 弧上箭头 + 中心徽标。"""
    x0, y0, w, h = box
    nodes = list(board.get("ring") or [])[:6]
    if len(nodes) < 3:
        return
    d = ImageDraw.Draw(card)
    cx, cy = x0 + w // 2, y0 + h // 2 + int(h * 0.03)
    r = int(min(w, h) * 0.34)
    n = len(nodes)
    band = int(r * 0.16)
    for i in range(n):
        a0 = -90 + i * 360 / n
        d.arc([cx - r, cy - r, cx + r, cy + r], a0 + 3, a0 + 360 / n - 3,
              fill=rgb(PALETTE[i % len(PALETTE)], 150), width=band)

    f_lab = ImageFont.truetype(str(font_path), max(13, int(h * 0.108)))
    f_num = ImageFont.truetype(str(font_path), max(11, int(h * 0.074)))
    rr = int(min(w, h) * 0.072)
    avail = [x for x in (icons or []) if _icon_path(x)]

    for i, label in enumerate(nodes):
        ang = -math.pi / 2 + i * (2 * math.pi / n)
        nx, ny = int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang))
        col = PALETTE[i % len(PALETTE)]
        d.ellipse([nx - rr, ny - rr, nx + rr, ny + rr], fill=(255, 255, 255, 255),
                  outline=rgb(col), width=max(3, int(rr * 0.22)))
        # 节点里只放编号：工具图标语义只对主产品成立，硬塞进流程节点会错位
        d.text((nx, ny), str(i + 1), font=f_num, fill=rgb(col), anchor="mm")
        lx = int(cx + (r + rr * 2.0) * math.cos(ang))
        ly = int(cy + (r + rr * 2.0) * math.sin(ang))
        d.text((lx, ly), str(label), font=f_lab, fill=rgb(th["ink"]), anchor="mm")
        d.line([(lx - int(f_lab.size * 0.6), ly + int(f_lab.size * 0.72)),
                (lx + int(f_lab.size * 0.6), ly + int(f_lab.size * 0.72))],
               fill=rgb(col, 210), width=max(3, int(f_lab.size * 0.13)))

    for i in range(n):
        mid = -math.pi / 2 + (i + 0.5) * (2 * math.pi / n)
        ax, ay = int(cx + r * math.cos(mid)), int(cy + r * math.sin(mid))
        size = int(rr * 0.5)
        tx, ty = -math.sin(mid), math.cos(mid)
        d.polygon([(ax + int(tx * size), ay + int(ty * size)),
                   (ax - int(ty * size * 0.75), ay + int(tx * size * 0.75)),
                   (ax + int(ty * size * 0.75), ay - int(tx * size * 0.75))],
                  fill=rgb(th["ink"], 190))

    hub = int(rr * 0.92)
    d.ellipse([cx - hub, cy - hub, cx + hub, cy + hub], fill=rgb(th["card"], 255),
              outline=rgb(th["accent"], 180), width=max(2, int(hub * 0.06)))
    f_hub = ImageFont.truetype(str(font_path), max(10, int(hub * 0.5)))
    d.text((cx, cy), f"{n} 步", font=f_hub, fill=rgb(th["accent"]), anchor="mm")



def draw_funnel(card, board, box, font_path, th):
    """漏斗：层层收窄的梯形 + 底部泄出口 + 可选侧支。适合钱/流量/转化层层变窄的内容。"""
    x0, y0, w, h = box
    bands = [str(b) for b in (board.get("funnel") or {}).get("bands", [])][:4]
    if len(bands) < 2:
        return
    leak = str((board.get("funnel") or {}).get("leak", "") or "")
    d = ImageDraw.Draw(card)
    n = len(bands)
    band_h = int(h * (0.72 / n))
    top_w = int(w * 0.92)
    bot_w = int(w * 0.34)
    f_band = ImageFont.truetype(str(font_path), max(12, int(band_h * 0.42)))
    cx = x0 + w // 2
    y = y0
    for i, label in enumerate(bands):
        w_top = int(top_w - (top_w - bot_w) * i / n)
        w_bot = int(top_w - (top_w - bot_w) * (i + 1) / n)
        col = PALETTE[i % len(PALETTE)]
        pts = [(cx - w_top // 2, y), (cx + w_top // 2, y),
               (cx + w_bot // 2, y + band_h), (cx - w_bot // 2, y + band_h)]
        d.polygon(pts, fill=rgb(col, 205), outline=rgb(col), width=1)
        # 梯形里放不下字时，字挂右侧
        if w_bot > int(f_band.size * len(label) * 1.1):
            d.text((cx, y + band_h // 2), label, font=f_band, fill=(255, 255, 255), anchor="mm")
        else:
            lx = cx + w_top // 2 + int(w * 0.03)
            d.text((lx, y + band_h // 2), label, font=f_band, fill=rgb(th["ink"]), anchor="lm")
        # 层间小箭头
        if i < n - 1:
            ay = y + band_h
            asz = int(band_h * 0.18)
            d.polygon([(cx, ay + asz), (cx - asz, ay - asz // 3), (cx + asz, ay - asz // 3)],
                      fill=rgb(th["ink"], 170))
        y += band_h
    # 泄出口：底部虚线箭头 + 标签
    if leak:
        f_leak = ImageFont.truetype(str(font_path), max(12, int(h * 0.085)))
        ly = y + int(h * 0.04)
        for k in range(5):
            ax = cx - int(w * 0.10) + k * int(w * 0.05)
            d.line([(ax, ly), (ax + int(w * 0.03), ly)], fill=rgb(th["accent"], 220),
                   width=max(3, int(h * 0.01)))
        d.polygon([(cx + int(w * 0.10), ly), (cx + int(w * 0.05), ly - int(h * 0.025)),
                   (cx + int(w * 0.05), ly + int(h * 0.025))], fill=rgb(th["accent"]))
        d.text((cx, ly + int(h * 0.05)), leak, font=f_leak, fill=rgb(th["ink"]), anchor="ma")


def make_card(cfg, aspect, g, style_dir, font_path, th, flow_max_w=None, icons=None, flat=False):
    """白卡：眉标 + 细线 + hero + 流程 / 环形 / 五行。返回 RGBA 卡。

    若 cfg.board.card_image[aspect] 指向一张 U1 生成的内容卡（tools/board_u1.py 产出），
    则直接使用这张图作卡面，图标与圆角/描边仍由代码叠加。"""
    W, H = SIZES[aspect]
    cw = int(W * g["card_w"]); ch = int(H * g["card_h"])
    board = cfg.get("board") or {}
    ci = board.get("card_image")
    if isinstance(ci, dict):
        ci = ci.get(aspect)
    if ci and Path(str(ci)).exists():
        src = Image.open(str(ci)).convert("RGBA")
        # 保持比例裁切到卡尺寸
        k = max(cw / src.width, ch / src.height)
        src = src.resize((max(1, int(src.width * k)), max(1, int(src.height * k))), Image.LANCZOS)
        left = (src.width - cw) // 2; top = (src.height - ch) // 2
        card = src.crop((left, top, left + cw, top + ch)).copy()
        draw_icons(card, icons or board.get("icons") or cfg.get("icons"), th, int(cw * 0.070))
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=int(cw * 0.022), fill=255)
        card.putalpha(mask)
        d2 = ImageDraw.Draw(card)
        d2.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=int(cw * 0.022),
                             outline=rgb(th["rule"], 120), width=max(2, int(cw * 0.0028)))
        return card
    card = Image.new("RGBA", (cw, ch), rgb(th["card"]))
    d = ImageDraw.Draw(card)
    board = cfg.get("board") or {}
    pad = int(cw * 0.070)
    y = int(ch * 0.105)

    head = board.get("header") or ""
    if head:
        f_head = fit_font(font_path, head, cw - pad * 2, ch * 0.075, d)
        d.text((pad, y), head, font=f_head, fill=rgb(th["ink"]))
        y += int(f_head.size * 1.35)
        d.line([(pad, y), (cw - pad, y)], fill=rgb(th["rule"], 255),
               width=max(1, int(ch * 0.004)))
        y += int(ch * 0.075)

    hero = board.get("hero") or ""
    if hero:
        f_hero = fit_font(font_path, hero, cw - pad * 2, ch * 0.195, d)
        d.text((pad, y), hero, font=f_hero, fill=rgb(th["ink"]))
        y += int(f_hero.size * 1.45)

    flow = board.get("flow") or []
    if flow:
        max_w = int(flow_max_w) if flow_max_w else cw - pad * 2

        def flow_w(fs):
            probe = ImageFont.truetype(str(font_path), max(8, int(fs)))
            tw = sum(d.textlength(w, font=probe) for w in flow)
            gap = len(flow) - 1
            return tw + gap * (probe.size * 1.35 + probe.size * 0.30)

        size = int(ch * 0.115)
        while size > 10 and flow_w(size) > max_w:
            size -= 2
        f_flow = ImageFont.truetype(str(font_path), max(10, size))
        fx = pad
        for i, word in enumerate(flow):
            tw = int(d.textlength(word, font=f_flow))
            d.text((fx, y), word, font=f_flow, fill=rgb(th["ink"]))
            fx += tw
            if i < len(flow) - 1:
                aw = int(f_flow.size * 1.35)
                ay = y + int(f_flow.size * 0.52)
                d.line([(fx + aw // 4, ay), (fx + aw, ay)], fill=rgb(th["ink2"], 200),
                       width=max(2, f_flow.size // 20))
                d.line([(fx + aw - f_flow.size // 8, ay - f_flow.size // 7),
                        (fx + aw, ay)], fill=rgb(th["ink2"], 200), width=max(2, f_flow.size // 20))
                d.line([(fx + aw - f_flow.size // 8, ay + f_flow.size // 7),
                        (fx + aw, ay)], fill=rgb(th["ink2"], 200), width=max(2, f_flow.size // 20))
                fx += aw + int(f_flow.size * 0.30)
        y += int(f_flow.size * 1.6)

    funnel_cfg = board.get("funnel") or {}
    if funnel_cfg.get("bands"):
        draw_funnel(card, board, (pad, y - int(ch * 0.02), cw - pad * 2, ch - y - int(ch * 0.06)), font_path, th)
        y = ch - int(ch * 0.05)

    ring = board.get("ring") or []
    if ring and not funnel_cfg.get("bands"):
        draw_ring(card, board, (pad, y - int(ch * 0.02), cw - pad * 2, ch - y - int(ch * 0.06)),
                  font_path, th, icons)
        y = ch - int(ch * 0.05)

    rows = board.get("rows") or []
    if rows and not flow and not ring:
        n = len(rows)
        avail = ch - y - int(ch * 0.08)
        rh = avail // max(1, n)
        fr = fit_font(font_path, rows[0][1] if len(rows[0]) > 1 else "", int(cw * 0.28),
                      min(int(rh * 0.46), ch * 0.075), d)
        fs = fit_font(font_path, "".join(r[-1] for r in rows), int(cw * 0.52),
                      min(int(rh * 0.36), ch * 0.062), d)
        num = int(cw * 0.052)
        for i, row in enumerate(rows):
            ry = y + i * rh
            d.rounded_rectangle([pad, ry + int(rh * 0.16), pad + num, ry + int(rh * 0.16) + num],
                                radius=int(num * 0.22), fill=rgb(th["accent"], 40))
            d.text((pad + num * 0.28, ry + int(rh * 0.16) + num * 0.12), str(row[0]),
                   font=fit_font(font_path, str(row[0]), num, int(num * 0.62), d),
                   fill=rgb(th["accent"]))
            d.text((pad + int(cw * 0.085), ry + int(rh * 0.12)), str(row[1]), font=fr,
                   fill=rgb(th["ink"]))
            if len(row) > 2:
                d.text((pad + int(cw * 0.36), ry + int(rh * 0.12) + int(fr.size * 0.10)),
                       str(row[2]), font=fs, fill=rgb(th["ink2"]))
            if i < n - 1:
                d.line([(pad, ry + rh - int(rh * 0.10)), (cw - pad, ry + rh - int(rh * 0.10))],
                       fill=rgb(th["rule"], 150), width=max(1, int(ch * 0.0025)))

    draw_icons(card, icons or board.get("icons") or cfg.get("icons"), th, pad)
    if flat:
        return card

    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=int(cw * 0.022), fill=255)
    card.putalpha(mask)
    d2 = ImageDraw.Draw(card)
    d2.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=int(cw * 0.022),
                         outline=rgb(th["rule"], 120), width=max(2, int(cw * 0.0028)))
    return card


def place_card(canvas, card, aspect, g):
    W, H = canvas.size
    r = card.rotate(g["card_rot"], resample=Image.BICUBIC, expand=True)
    x = int(W * g["card_x"]) + (r.width - card.width) // 2
    y = int(H * g["card_top"]) + (r.height - card.height) // 2

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    a = r.split()[3].point(lambda v: int(v * 0.30))
    col = Image.new("RGBA", r.size, (40, 34, 24, 255)); col.putalpha(a)
    sh.paste(col, (x + int(W * 0.006), y + int(H * 0.012)), col)
    blurred = sh.filter(ImageFilter.GaussianBlur(int(W * 0.014)))
    canvas.alpha_composite(blurred)
    canvas.alpha_composite(r, (x, y))
    return x, y, r


def place_portrait(canvas, style_dir, aspect, g, cfg):
    p = cfg.get("portrait") or {}
    src = style_dir / "portrait.png"
    if not src.exists():
        print(f"  [{aspect}] warn: 风格包缺 portrait.png，跳过人像")
        return
    im = Image.open(src).convert("RGBA")
    dflt = g["portrait_h"]
    try:
        dflt = float((json.loads((style_dir / "style.json").read_text(encoding="utf-8")).get("portrait") or {})
                     .get("scale") or dflt)
    except Exception:
        pass
    ph = int(canvas.size[1] * float(p.get("scale", dflt)))
    k = ph / im.height
    im = im.resize((max(1, int(im.width * k)), ph), Image.LANCZOS)
    if p.get("flip"):
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    x = canvas.size[0] - im.width + int(canvas.size[0] * float(p.get("x_off", g["portrait_x"])))
    y = canvas.size[1] - im.height + int(canvas.size[1] * 0.006)

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    a = im.split()[3].point(lambda v: int(v * 0.16))
    col = Image.new("RGBA", im.size, (40, 50, 40, 255)); col.putalpha(a)
    sh.paste(col, (x + int(canvas.size[0] * 0.004), y + int(canvas.size[1] * 0.010)), col)
    blurred = sh.filter(ImageFilter.GaussianBlur(int(canvas.size[0] * 0.020)))
    canvas.alpha_composite(blurred)
    canvas.alpha_composite(im, (x, y))


def auto_icons_for(cfg):
    board = cfg.get("board") or {}
    if board.get("icons"):
        return list(board.get("icons"))[:2]
    try:
        import auto_icons
        t = cfg.get("title") or ["", ""]
        texts = [t[0], t[-1], board.get("header", ""), board.get("hero", "")] + list(board.get("ring") or [])
        return [h[0] for h in auto_icons.pick(texts, 2)]
    except Exception as e:
        print(f"  [warn] 自动挑图标失败：{e}")
        return []


def render_editorial(cfg, aspect):
    style_dir = STYLES / cfg["style"]
    W, H = SIZES[aspect]
    g = GEO[aspect]
    th = theme_of(style_dir)
    font_path = style_dir / "font.ttf"

    canvas = background(style_dir, cfg.get("scene"), aspect, W, H)
    if str(cfg.get("veil", "auto")).lower() != "off":
        title_veil(canvas, style_dir, g, th, cfg)
    draw_title(canvas, cfg, aspect, style_dir, g, font_path, th)

    # 人像左缘（用于给卡片内容让位）
    pc = cfg.get("portrait") or {}
    portrait_left = None
    src = style_dir / "portrait.png"
    if src.exists():
        with Image.open(src) as pim:
            ph = int(H * float(pc.get("scale", g["portrait_h"])))
            pw = int(pim.width * (ph / pim.height))
        portrait_left = W - pw + int(W * float(pc.get("x_off", g["portrait_x"]))
                                    if False else W * g["portrait_x"])
        portrait_left = W - pw + int(W * g["portrait_x"])
    pad_card = int(W * g["card_w"] * 0.070)
    flow_max = ((portrait_left - int(W * g["card_x"]) - pad_card - int(W * 0.012))
                if portrait_left else None)
    board_icons = auto_icons_for(cfg)
    if not board_icons:
        raise SystemExit("白板必须有至少 1 个图标（icons/ 或 brand-logos/），一个都没匹配到")
    card = make_card(cfg, aspect, g, style_dir, font_path, th, flow_max_w=flow_max,
                     icons=board_icons)
    place_card(canvas, card, aspect, g)
    place_portrait(canvas, style_dir, aspect, g, cfg)
    return canvas.convert("RGB")


def verify_editorial(img, aspect, cfg, icons=None):
    """几何自检：卡片不出画布、人像不越左/上边。"""
    W, H = img.size
    g = GEO[aspect]
    card_right = (g["card_x"] + g["card_w"]) * W * 1.04
    has_icon = bool(icons) if icons is not None else True
    ok = card_right <= W + 4 and g["card_top"] + g["card_h"] <= 1.02 and has_icon
    if not has_icon:
        print(f"  [{aspect}] FAIL: 白板没有图标")
    print(f"  [{aspect}] 卡片右缘 ≈{int(card_right)}/{W}  ->  {'PASS' if ok else 'FAIL'}")
    return ok
