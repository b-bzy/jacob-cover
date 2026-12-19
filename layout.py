#!/usr/bin/env python3
"""jacob-cover 布局引擎：读 config.json，出三画幅封面。

布局硬规则（引擎强制）：
- 标题左上，两行，占画宽 86-90%
- 白板宽 80-88% 画宽，右缘在画布内，底不出画布
- 人像画高 34-38%，右下，只压白板右端、不越画布
- 分隔线只画到文字尾部
- 图标贴内容块尾部、垂直居中、纯图标
- 层序：白板 → 人像 → 标题
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL = Path(__file__).parent
STYLE = SKILL / "styles"
INK = (32, 28, 24); INK2 = (86, 78, 68); CREAM = (255, 252, 245)
ACCENT = (108, 120, 128)
# 风格主题（styles/<name>/style.json 的 theme 段可覆盖；缺省即宫崎骏现值）
THEME = {
    "ink": "#201C18", "ink2": "#564E44", "cream": "#FFFCF5", "accent": "#6C7880",
    "board_fill": "#FFFCF6", "board_line": "#E0D6C6", "board_head": "#FAF6EE",
    "board_text": "#4E463C", "board_num": "#967658", "board_sub": "#786E62",
    "board_rowline": "#D8CEC0",
    "board_dots": ["#EE786C", "#F0BE60", "#8CC48C"],
    # 标题区那层"奶白纱"：宫崎骏靠它把天空压淡；别的风格可以换色/减淡/关掉
    "veil": {"color": "#FDF9F0", "alpha": 158, "steps": 60,
             "outer": [-0.34, -0.28, 0.78, 0.98],
             "inner": [0.32, 0.26, 0.48, 0.50],
             "blur": 0.05},
}


def hex_rgba(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def apply_theme(style_dir):
    """把 style.json 的 theme 合进全局色值；没有 style.json 就是原来的样子。"""
    global INK, INK2, CREAM, ACCENT, THEME
    th = dict(THEME)
    sj = style_dir / "style.json"
    if sj.exists():
        try:
            th.update(json.loads(sj.read_text()).get("theme", {}) or {})
        except Exception as e:
            print(f"  [warn] {sj.name} 读取失败：{e}")
    THEME = th
    INK = hex_rgba(th["ink"])[:3]
    INK2 = hex_rgba(th["ink2"])[:3]
    CREAM = hex_rgba(th["cream"])[:3]
    ACCENT = hex_rgba(th["accent"])[:3]

ASPECTS = {"4x3": (1280, 960, 0.80, 0.395),
           "3x4": (960, 1280, 0.88, 0.335),
           "16x9": (2048, 1152, 0.80, 0.44)}

def board_size(aspect):
    """白板像素尺寸（tools/board_check.py 与 build() 共用同一套公式）。"""
    W, H, fw, fh = ASPECTS[aspect]
    return int(W * fw), int(H * fh)

def fit(font_path, text, maxw, start):
    F = start
    while F > 16:
        f = ImageFont.truetype(str(font_path), F)
        if ImageDraw.Draw(Image.new("RGB", (4, 4))).textlength(text, font=f) <= maxw:
            return f, F
        F -= 2
    return ImageFont.truetype(str(font_path), 16), 16

def bg(style_dir, W, H, aspect):
    b = Image.open(style_dir / f"bg-{aspect}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    veil = THEME.get("veil")
    if not veil:
        return b.convert("RGBA")
    o, n, steps = veil["outer"], veil["inner"], int(veil.get("steps", 60))
    alpha = int(veil.get("alpha", 158))
    v = Image.new("L", (W, H), 0); d = ImageDraw.Draw(v)
    for i in range(steps):
        t = i / steps
        box = [(o[k] + (n[k] - o[k]) * t) * (W if k % 2 == 0 else H) for k in range(4)]
        d.ellipse([box[0], box[1], box[2], box[3]],
                  fill=int(alpha * (1 - t) ** 1.5))
    v = v.filter(ImageFilter.GaussianBlur(max(1, int(W * float(veil.get("blur", 0.05)))))
    )
    c = hex_rgba(veil.get("color", "#FDF9F0"))[:3]
    return Image.composite(Image.new("RGB", (W, H), c), b, v).convert("RGBA")

def board_face(w, h, header, rows, font_path):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    r = int(w * 0.022)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=hex_rgba(THEME["board_fill"], 252))
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, outline=hex_rgba(THEME["board_line"]), width=max(2, w // 420))
    bar = int(h * 0.135)
    head = hex_rgba(THEME["board_head"])
    d.rounded_rectangle([0, 0, w - 1, bar], radius=r, fill=head)
    d.rectangle([0, bar - int(bar * 0.45), w - 1, bar], fill=head)
    for i, c in enumerate(THEME.get("board_dots") or []):
        cx = int(w * 0.024) + i * int(w * 0.021); cy = int(bar * 0.50)
        rr = max(3, int(w * 0.0042))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=hex_rgba(c))
    f_bar = ImageFont.truetype(str(font_path), max(10, int(bar * 0.44)))
    d.text((int(w * 0.095), int(bar * 0.30)), header, font=f_bar, fill=hex_rgba(THEME["board_text"])[:3])

    pad = int(w * 0.038); top = bar + int(h * 0.055)
    n = max(1, len(rows))
    rowH = (h - top - int(h * 0.05)) // n; cap = rowH * 0.46
    f_n = ImageFont.truetype(str(font_path), max(10, int(min(w * 0.036, cap * 0.92))))
    f_r = ImageFont.truetype(str(font_path), max(10, int(min(w * 0.042, cap * 1.00))))
    f_s = ImageFont.truetype(str(font_path), max(9, int(min(w * 0.028, cap * 0.80))))
    text_col_w = 0
    for row in rows:
        sub = row[2] if len(row) > 2 else ""
        text_col_w = max(text_col_w, int(d.textlength(sub, font=f_s)))
    text_col_w += int(w * 0.012)
    for i, row in enumerate(rows):
        num, label = row[0], row[1]
        sub = row[2] if len(row) > 2 else ""
        cy = top + i * rowH + rowH // 2
        d.text((pad, cy), num, font=f_n, fill=(150, 118, 88), anchor="lm")
        d.text((pad + int(w * 0.072), cy), label, font=f_r, fill=INK, anchor="lm")
        if sub:
            d.text((pad + int(w * 0.150), cy), sub, font=f_s, fill=hex_rgba(THEME["board_sub"])[:3], anchor="lm")
        if i < n - 1:
            ly = top + (i + 1) * rowH
            d.line([(pad, ly), (pad + int(w * 0.150) + text_col_w, ly)],
                   fill=hex_rgba(THEME["board_rowline"], 130), width=1)
    return im

def board_image_face(src, w, h, fit=None):
    im = (src.convert("RGBA") if isinstance(src, Image.Image) else Image.open(src).convert("RGBA"))
    if fit == "contain":
        # 完整显示：整图缩放进白板，空余补透明（窗口栏底色透出），绝不裁内容
        k = min(w / im.width, h / im.height)
        small = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
        # 补边用风格包白板底色（不能透明：合成时透明会被当黑）
        fill = hex_rgba(THEME.get("board_fill", "#FFFCF6"))
        canvas = Image.new("RGBA", (w, h), fill)
        canvas.paste(small, ((w - small.width) // 2, (h - small.height) // 2))
        im = canvas
    else:
        k = max(w / im.width, h / im.height)
        im = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.LANCZOS)
        x = (im.width - w) // 2; y = (im.height - h) // 2
        im = im.crop((x, y, x + w, y + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(w * 0.022), fill=255)
    im.putalpha(mask)
    return im

def board_chrome(face, header, font_path, frame="plain"):
    """窗口栏：三个圆点 + 横条标题。
    frame="window"：做成"电脑程序窗口"——深一档的窗框、灰调标题栏、标准红黄绿三点、
                   标题栏底部分隔线、内侧留白，看起来像真窗口浮在背景上。
    """
    W, H = face.size
    d = ImageDraw.Draw(face)
    bar = int(H * 0.135)
    r = int(W * 0.022)
    if frame == "window":
        stroke = max(3, int(W * 0.0035))
        bar_fill = (238, 234, 224, 255)
        bar_line = (206, 196, 180, 255)
        ink = (58, 52, 44)
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, outline=(150, 140, 124, 255), width=stroke)
        d.rounded_rectangle([0, 0, W - 1, bar], radius=r, fill=bar_fill)
        d.rectangle([0, bar - int(bar * 0.5), W - 1, bar], fill=bar_fill)
        d.line([(0, bar), (W - 1, bar)], fill=bar_line, width=max(2, int(W * 0.0018)))
        dots = [(255, 95, 86), (255, 189, 46), (39, 201, 63)]
        for i, col in enumerate(dots):
            cx = int(W * 0.026) + i * int(W * 0.026); cy = int(bar * 0.50)
            rr = max(4, int(W * 0.0058))
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (255,))
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], 200, 330, fill=(120, 100, 80, 90), width=1)
        f_bar = ImageFont.truetype(str(font_path), max(10, int(bar * 0.42)))
        d.text((int(W * 0.105), int(bar * 0.30)), header, font=f_bar, fill=ink)
    else:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, outline=(224, 214, 198, 255),
                            width=max(2, W // 420))
        d.rounded_rectangle([0, 0, W - 1, bar], radius=r, fill=(250, 246, 238, 255))
        d.rectangle([0, bar - int(bar * 0.45), W - 1, bar], fill=(250, 246, 238, 255))
        d.line([(0, bar), (W - 1, bar)], fill=(224, 214, 198, 255), width=max(1, W // 700))
        for i, col in enumerate([(238, 120, 108), (240, 190, 96), (140, 196, 140)]):
            cx = int(W * 0.024) + i * int(W * 0.021); cy = int(bar * 0.50)
            rr = max(3, int(W * 0.0042))
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (255,))
        f_bar = ImageFont.truetype(str(font_path), max(10, int(bar * 0.44)))
        d.text((int(W * 0.095), int(bar * 0.30)), header, font=f_bar, fill=(78, 70, 60))
    return face

def icon_3d(path, size, depth=None):
    depth = depth or int(size * 0.20)
    ic = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    r = int(size * 0.24); mk = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=255)
    ic.putalpha(Image.composite(ic.split()[3], Image.new("L", (size, size), 0), mk))
    W, H = size, size + depth
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(out)
    d2.rounded_rectangle([0, 0, size - 1, H - 1], radius=r, fill=(130, 118, 100, 255))
    out.alpha_composite(ic, (0, 0))
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
    hd.polygon([(0, 0), (size, 0), (size, int(size * .30)), (0, int(size * .46))], fill=(255, 255, 255, 46))
    m2 = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m2).rounded_rectangle([0, 0, size - 1, H - 1], radius=r, fill=255)
    out.alpha_composite(Image.composite(hl, Image.new("RGBA", (W, H), (0, 0, 0, 0)), m2))
    d2.rounded_rectangle([0, 0, size - 1, H - 1], radius=r, outline=(255, 255, 255, 90), width=max(1, size // 55))
    return out

def extrude(face, depth=12, tilt=-1.2):
    W, H = face.size; a = face.split()[3]
    dark = Image.new("RGBA", (W, H), (150, 138, 118, 255)); dark.putalpha(a)
    out = Image.new("RGBA", (W, H + depth), (0, 0, 0, 0))
    out.alpha_composite(dark, (0, depth)); out.alpha_composite(face, (0, 0))
    out = out.rotate(tilt, resample=Image.BICUBIC, expand=True)
    bb = out.getbbox()
    return out.crop(bb) if bb else out

def place(c, obj, xy, soft=0.17, blur=34, dy=18):
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    a = obj.split()[3].point(lambda v: int(v * soft))
    col = Image.new("RGBA", obj.size, (58, 48, 34, 255)); col.putalpha(a)
    sh.paste(col, (xy[0] + int(c.size[0] * 0.004), xy[1] + dy), col)
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    c.alpha_composite(obj, xy)

def title_block(c, x, y, colw, lines, font_path, max_h=None, cap_px=None):
    d = ImageDraw.Draw(c)
    cap = int(cap_px) if cap_px else int(colw * 0.24)
    if max_h:
        cap = min(cap, max(18, int(max_h / (1.22 * max(1, len(lines))))))
    f, F = fit(font_path, max(lines, key=len), int(colw * 0.99), cap)
    lh = int(F * 1.22)
    lay = Image.new("RGBA", c.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    sw = max(2, int(F * 0.018))
    for i, t in enumerate(lines):
        ld.text((x, y + i * lh), t, font=f, fill=(255, 253, 246, 200), stroke_width=sw, stroke_fill=(255, 253, 246, 200))
    c.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.1)))
    for i, t in enumerate(lines):
        d.text((x, y + i * lh), t, font=f, fill=INK)
    end = y + len(lines) * lh
    uw = min(colw, int(d.textlength(lines[-1], font=f) * 1.02))
    by = end - int(F * 0.02)
    br = Image.new("RGBA", c.size, (0, 0, 0, 0)); bd = ImageDraw.Draw(br)
    bd.line([(x, by), (x + uw, by)], fill=ACCENT + (120,), width=max(4, int(F * 0.05)))
    c.alpha_composite(br.filter(ImageFilter.GaussianBlur(1.4)))
    return by + int(F * 0.16)

def portrait(c, W, H, p, ratio=0.375, pos="br", flip=False, x_off=0.012):
    """人像：默认右下、画高 37.5%、右侧压出去一点点。
    pos: br 右下 / bl 左下 / rm 右中 / bc 底部居中
    flip: 水平镜像（让人物朝向标题/白板）
    x_off: 左侧内缩或外扩比例（正=往画布内缩，负=往画布外压）
    """
    ph = int(H * ratio); k = ph / p.height
    p = p.resize((int(p.width * k), ph), Image.LANCZOS)
    if flip:
        p = p.transpose(Image.FLIP_LEFT_RIGHT)
    if pos == "bl":
        px = -int(W * 0.012); py = H - p.height + int(H * 0.006)
    elif pos == "rm":
        px = W - p.width + int(W * x_off); py = (H - p.height) // 2 + int(H * 0.06)
    elif pos == "bc":
        px = (W - p.width) // 2 + int(W * x_off); py = H - p.height + int(H * 0.006)
    else:
        px = W - p.width + int(W * x_off); py = H - p.height + int(H * 0.006)
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    a = p.split()[3].point(lambda v: int(v * 0.18))
    col = Image.new("RGBA", p.size, (56, 70, 44, 255)); col.putalpha(a)
    sh.paste(col, (px + int(W * 0.003), py + int(H * 0.008)), col)
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(int(W * 0.025))))
    c.alpha_composite(p, (px, py))

def icon_file(name):
    """图标可来自 icons/ 或 brand-logos/；不存在返回 None。"""
    for base in (SKILL / "icons", SKILL / "brand-logos"):
        p = base / name
        if p.exists():
            return p
    return None


def icons_on_board(im, w, pad, top, rowH, rows, text_col_w, icon_paths, limit_x=None):
    icon_paths = [n for n in (icon_paths or []) if icon_file(n)]
    if not icon_paths:
        return
    isz = int(w * 0.075 * (1.35 if w < 900 else 1.0)); gp = int(isz * 0.24)
    n = len(icon_paths)
    # 图标不许撞进人像区：先缩尺寸，缩到底还放不下就丢末尾的图标
    def _need(size, count, gap): return size * count + gap * (count - 1)
    if limit_x:
        gx0 = pad + int(w * 0.150) + text_col_w + int(w * 0.032)
        while n > 0 and gx0 + _need(isz, n, gp) > limit_x:
            while isz > int(w * 0.045) and gx0 + _need(isz, n, gp) > limit_x:
                isz -= 2; gp = int(isz * 0.24)
            if gx0 + _need(isz, n, gp) > limit_x and n > 1:
                n -= 1
            else:
                break
        icon_paths = list(icon_paths)[:n]
    gw = isz * n + gp * (n - 1)
    gx = pad + int(w * 0.150) + text_col_w + int(w * 0.032)
    content_bottom = top + len(rows) * rowH
    gy = (top + content_bottom) // 2 - isz // 2
    sh = Image.new("RGBA", (w, im.height), (0, 0, 0, 0))
    x = gx
    for rel in icon_paths:
        obj = icon_3d(icon_file(rel), isz)
        a = obj.split()[3].point(lambda v: int(v * 0.20))
        col = Image.new("RGBA", obj.size, (70, 58, 42, 255)); col.putalpha(a)
        sh.paste(col, (x + int(isz * 0.04), gy + int(isz * 0.10)), col)
        x += isz + gp
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(int(isz * 0.12))))
    x = gx
    for rel in icon_paths:
        obj = icon_3d(icon_file(rel), isz)
        im.alpha_composite(obj, (x, gy))
        x += isz + gp

def brand_anchor(c, brand, x, y, h, font_path):
    """标题上方的品牌锚点：纯图形 Logo；brand.text 有值时才补小字标。"""
    p = Image.open(brand["path"]).convert("RGBA")
    k = h / p.height
    p = p.resize((max(1, int(p.width * k)), h), Image.LANCZOS)
    c.alpha_composite(p, (x, y))
    label = str(brand.get("text") or "").strip()
    if label:
        f = ImageFont.truetype(str(font_path), max(10, int(h * 0.42)))
        d = ImageDraw.Draw(c)
        d.text((x + p.width + int(h * 0.35), y + int(h * 0.52)), label, font=f, fill=INK, anchor="lm")


def build(cfg, aspect):
    style_dir = STYLE / cfg["style"]
    scene = cfg.get("scene")
    bg_dir = style_dir
    if scene:
        cand = style_dir / "scenes" / scene
        if (cand / f"bg-{aspect}.png").exists():
            bg_dir = cand
        else:
            print(f"  [{aspect}] warn: 场景 {scene} 缺 bg-{aspect}.png，回退风格包背景")
    apply_theme(style_dir)
    font_path = style_dir / "font.ttf"
    board_font = style_dir / "font_board.ttf"
    if not board_font.exists():
        board_font = font_path
    portrait_img = Image.open(style_dir / "portrait.png").convert("RGBA")
    pc = cfg.get("portrait") or {}
    board = cfg["board"]
    btype = board.get("type", "list")
    if aspect == "4x3":
        W, H = 1280, 960; m = 56; colw = int(W * 0.90); bw, bh = int(W * 0.80), int(H * 0.395)
    elif aspect == "3x4":
        W, H = 960, 1280; m = 52; colw = int(W * 0.92); bw, bh = int(W * 0.88), int(H * 0.335)
    else:
        W, H = 2048, 1152; m = 92; colw = int(W * 0.58); bw, bh = int(W * 0.80), int(H * 0.44)
    if btype == "evidence":
        src = (board.get("images") or {}).get(aspect) or board.get("image")
        if src and Path(str(src)).exists():
            with Image.open(src) as im:
                bh = int(min(max(bw / (im.width / im.height), H * 0.34), H * 0.46))

    c = bg(bg_dir, W, H, aspect)
    top = int(H * (0.055 if aspect == "4x3" else 0.040 if aspect == "3x4" else 0.050))
    brand = cfg.get("brand") or {}
    if brand.get("path"):
        brand_h = int(H * 0.05)
        brand_anchor(c, brand, m, top, brand_h, board_font)
        top += brand_h + int(H * 0.012)

    # 白板紧跟标题下方（旧版观感）：标题过长时按剩余高度收缩，
    # 保证白板底边不超过 H-0.035H，绝不顶出画布
    bottom = int(H * 0.035)
    max_board_y = H - bottom - bh
    gap = int(H * 0.022)
    max_h = max_board_y - gap - top - 30
    ty = title_block(c, m, top, colw, cfg["title"], font_path, max_h=max_h,
                     cap_px=cfg.get("title_cap_px"))
    board_y = min(ty + gap, max_board_y)

    board_fit = "contain" if (btype == "evidence" or board.get("fit") == "contain") else None
    if btype in ("image", "diagram", "evidence"):
        src = (board.get("images") or {}).get(aspect) or board.get("image")
        if btype == "diagram" and not src:
            import diagram
            try:
                _img, _meta = diagram.generate(
                    board.get("shape", "funnel"), board.get("content", {}),
                    bw, bh, board_font, THEME, return_meta=True,
                    fs_boost=(2048 / 1280 if aspect == "16x9" else 1.0))
                face = board_image_face(_img, bw, bh, fit=board_fit)
                if _meta and _meta.get("nodes", 0) > 7:
                    print(f"  [{aspect}] warn: 白板节点 {_meta['nodes']} > 7")
            except TypeError:
                face = board_image_face(
                    diagram.generate(board.get("shape", "funnel"), board.get("content", {}),
                                     bw, bh, board_font, THEME), bw, bh, fit=board_fit)
        else:
            if btype == "evidence" and board.get("chrome", True):
                # 证据卡自带内容，窗口栏不能压住它：先留出 bar 的高度，再把卡放进去
                bar = int(bh * 0.135)
                inset = int(bw * 0.012) if str(board.get("frame", "plain")) == "window" else 0
                content = board_image_face(src, bw - inset * 2, bh - bar - inset, fit=board_fit)
                face = Image.new("RGBA", (bw, bh), hex_rgba(THEME["board_fill"])[:3] + (255,))
                face.alpha_composite(content, (inset, bar))
            else:
                face = board_image_face(src, bw, bh, fit=board_fit)
        if board.get("chrome", True):
            face = board_chrome(face, board.get("header", ""), board_font, str(board.get("frame", "plain")))
    else:
        face = board_face(bw, bh, board.get("header", ""), board.get("rows", []), board_font)
        # 图标画在白板内
        rows = board.get("rows", [])
        bar = int(bh * 0.135); top = bar + int(bh * 0.055)
        n = max(1, len(rows))
        rowH = (bh - top - int(bh * 0.05)) // n
        f_s = ImageFont.truetype(str(board_font), max(9, int(min(bw * 0.028, rowH * 0.46 * 0.80))))
        d0 = ImageDraw.Draw(face)
        tcw = 0
        for row in rows:
            sub = row[2] if len(row) > 2 else ""
            tcw = max(tcw, int(d0.textlength(sub, font=f_s)))
        tcw += int(bw * 0.012)
        ph = int(H * float(pc.get("scale", 0.375))); k = ph / portrait_img.height
        pwid = int(portrait_img.width * k)
        ppx = (W - pwid + int(W * float(pc.get("x_off", 0.012)))
               if pc.get("pos", "br") in ("br", "rm") else -int(W * 0.012))
        icons_on_board(face, bw, int(bw * 0.038), top, rowH, rows, tcw,
                       cfg.get("icons", []), limit_x=ppx - int(bw * 0.015))
    win = extrude(face, depth=12, tilt=-1.2)
    place(c, win, (m, board_y))
    portrait(c, W, H, portrait_img, float(pc.get("scale", 0.375)),
             str(pc.get("pos", "br")), bool(pc.get("flip", False)),
             float(pc.get("x_off", 0.012)))
    return c.convert("RGB")

def verify(img, aspect, cfg=None):
    """按版面几何判断窗口是否出血：右缘 = 左边距 + 白板宽（+ 挤出 18px）；底缘不出画布。
    不用像素探白——白底风格会把背景当窗口，误报 FAIL。"""
    W, H = img.size
    if aspect == "4x3":
        CW, CH, m, bw = 1280, 960, 56, int(1280 * 0.80)
    elif aspect == "3x4":
        CW, CH, m, bw = 960, 1280, 52, int(960 * 0.88)
    else:
        CW, CH, m, bw = 2048, 1152, 92, int(2048 * 0.80)
    bh = int(CH * {"4x3": 0.395, "3x4": 0.335, "16x9": 0.44}[aspect])
    if cfg and (cfg.get("board") or {}).get("type") == "evidence":
        src = (cfg["board"].get("images") or {}).get(aspect) or cfg["board"].get("image")
        if src and Path(str(src)).exists():
            with Image.open(src) as im:
                bh = int(min(max(bw / (im.width / im.height), CH * 0.34), CH * 0.46))
    k = W / CW
    right = (m + bw + 18) * k
    bottom_edge = (CH - int(CH * 0.035) + 8) * k
    ok = right <= W - 4 and bottom_edge <= H + 1
    print(f"  [{aspect}] 窗口右缘 ≈{int(right)}/{W}　底缘 ≈{int(bottom_edge)}/{H}  ->  {'PASS' if ok else 'FAIL'}")
    return ok

def main():
    cfg_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SKILL / "config.json"
    cfg = json.loads(Path(cfg_path).read_text())
    try:
        sys.path.insert(0, str(SKILL / "tools"))
        import guard
        cfg, notes = guard.apply(cfg)
        if notes:
            (Path(cfg_path).parent / "guard_notes.json").write_text(
                json.dumps({"ran_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                            "entries": notes}, ensure_ascii=False, indent=2), encoding="utf-8")
            for n in notes:
                print(f'  [guard/{n["action"]}] {n["field"]}: {n["reason"]}')
            Path(cfg_path).write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception as e:
        print(f"  [warn] guard 未执行：{e}")
    out_dir = cfg.get("output_dir", "封面/jacob-cover")
    video = cfg.get("video", "")
    if "<视频名>" in out_dir and video:
        out_dir = out_dir.replace("<视频名>", Path(video).stem)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    all_ok = True
    if str(cfg.get("style", "")).lower() in ("random", "auto"):
        # 不再裸 random.choice：走 pick_style（内容匹配 + 最近去重 + 使用次数均衡）
        try:
            sys.path.insert(0, str(SKILL / "tools"))
            import pick_style
            tags = cfg.get("style_tags") or []
            chosen = pick_style.pick(tags=tags, seed=cfg.get("style_seed"),
                                     record=bool(cfg.get("style_record", True)))[0]
            cfg["style"] = chosen["pack"]
            print(f"  [style] auto -> {cfg['style']}（{chosen['name']}）")
        except Exception as e:
            import random
            packs = sorted(d.parent.name for d in STYLES.glob("*/style.json")
                           if (d.parent / "bg-3x4.png").exists() and (d.parent / "portrait.png").exists())
            cfg["style"] = random.choice(packs) if packs else "ghibli"
            print(f"  [style] auto 回退随机：{e} -> {cfg['style']}")
    editorial = str(cfg.get("layout", "")).lower() == "editorial"
    board_icons = []
    if editorial:
        import layout_editorial
        board_icons = layout_editorial.auto_icons_for(cfg)
    for aspect in cfg.get("aspects", ["4x3", "3x4", "16x9"]):
        img = (layout_editorial.render_editorial(cfg, aspect) if editorial
               else build(cfg, aspect))
        if aspect == "16x9":
            img = img.resize((1280, 720), Image.LANCZOS)
        out = out_dir / f"正式封面_{aspect}.png"
        img.save(out)
        print(f"  [{aspect}] saved {out} {img.size}")
        all_ok &= (layout_editorial.verify_editorial(img, aspect, cfg, icons=board_icons) if editorial
                   else verify(img, aspect, cfg))
    print("ALL PASS" if all_ok else "HAS FAILURES")

if __name__ == "__main__":
    main()
