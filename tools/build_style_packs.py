#!/usr/bin/env python3
"""生成 / 维护 jacob-cover 风格包。

现在只有一个程序化绘制包：ink 国风水墨淡彩。
2026-12-15 废弃：lineart（极简单线线稿）、editorial（清爽科技杂志）——
归档在仓库 `_资料/废弃风格-2026-12-15/`。

默认 **只写 style.json 和字体**，不碰背景和人像：背景与 ink 人像现在是
`sensenova-u1-pro` 出的图（见 tools/gen_images.py），跑本脚本不该把它们覆盖掉。
确需重画程序化背景时加 `--draw-bg`。

用法：
  python3 tools/build_style_packs.py            # 只刷新 style.json / 字体
  python3 tools/build_style_packs.py ink        # 同上，指定包
  python3 tools/build_style_packs.py ink --draw-bg   # 才重画背景与人像
"""
import json, math, os, random, shutil, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageEnhance, ImageOps

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"

GHIBLI_PORTRAIT = Path("/Users/jacob/Desktop/Jacob-自媒体/已发布|OPC工作台-2026-12-13/"
                       "05_过程素材/04_卡通素材/卡通/卡通-ghibli-透明.png")
WENKAI = STYLES / "ghibli" / "font.ttf"

ASPECTS = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}


# ---------------------------------------------------------------- 绘制工具
def rgba_layer(size, rgb):
    """同色 RGB + alpha 0 的层：模糊时不会把透明黑带进画面。"""
    return Image.new("RGBA", size, tuple(rgb) + (0,))


def blur(lay, r):
    return lay.filter(ImageFilter.GaussianBlur(max(0.01, r)))


def catmull(pts, samples=26):
    """Catmull-Rom 穿过控制点，得到一条顺滑长笔画（避免折线感）。"""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(len(P) - 3):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def cloud(W, H, cx, cy, rx, ry, rgb, alpha, blur_r, seed, n=5):
    """多椭圆叠加 → 云/雾团（alpha 累加，边缘自然）。"""
    lay = rgba_layer((W, H), rgb)
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed)
    for _ in range(n):
        ox = rnd.uniform(-0.35, 0.35) * rx
        oy = rnd.uniform(-0.30, 0.30) * ry
        k = rnd.uniform(0.62, 1.0)
        d.ellipse([cx + ox - rx * k, cy + oy - ry * k,
                   cx + ox + rx * k, cy + oy + ry * k], fill=tuple(rgb) + (alpha,))
    return blur(lay, blur_r)


def add_grain(im, amount=10, blur_r=0.5):
    n = Image.effect_noise(im.size, amount).convert("L")
    if blur_r:
        n = n.filter(ImageFilter.GaussianBlur(blur_r))
    n = n.point(lambda v: max(0, min(255, int(255 + (v - 128) * 0.55))))
    return ImageChops.multiply(im, Image.merge("RGB", (n, n, n)))


def paper(W, H, tint=(246, 241, 231), mottle=(237, 230, 216), strength=24, seed=7):
    """宣纸/纸感底：大块云斑 + 极细纤维。"""
    rnd = random.Random(seed)
    base = Image.new("RGB", (W, H), tint)
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for _ in range(26):
        r = rnd.uniform(0.18, 0.55) * W
        cx = rnd.uniform(-0.15, 1.15) * W
        cy = rnd.uniform(-0.15, 1.15) * H
        d.ellipse([cx - r, cy - r * 0.6, cx + r, cy + r * 0.6],
                  fill=rnd.randint(int(strength * 0.4), strength))
    m = m.filter(ImageFilter.GaussianBlur(W * 0.05))
    base = Image.composite(Image.new("RGB", (W, H), mottle), base, m)
    f = rgba_layer((W, H), (120, 108, 92))
    fd = ImageDraw.Draw(f)
    for _ in range(int(W * 0.30)):
        x = rnd.uniform(0, W); y = rnd.uniform(0, H)
        L = rnd.uniform(0.02, 0.08) * W
        fd.line([(x, y), (x + L, y + rnd.uniform(-1, 1))],
                fill=(120, 108, 92, rnd.randint(3, 10)), width=1)
    return Image.alpha_composite(base.convert("RGBA"), blur(f, 0.6))


def peak_ridge(W, H, base_y, peaks, n=280):
    """山脊：由若干圆头尖峰叠加，读起来是"山"而不是"浪"。"""
    pts = []
    for i in range(n + 1):
        x = i / n * W
        y = base_y
        for (px, ph, pw, rd) in peaks:
            dx = abs(x - px * W) / (pw * W)
            if dx < 1.0:
                y = min(y, base_y - ph * H * ((1.0 - dx) ** rd))
        pts.append((x, y))
    return pts


def wash(pts, W, H, rgb, alpha_top, blur_r, depth=0.16):
    """山体淡彩：只在脊线下"挂"depth 那么深，再往下回到纸色，绝不成灰板。"""
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts + [(W, H), (0, H)], fill=255)
    top = min(p[1] for p in pts)
    span = max(1.0, depth * H)
    grad = Image.new("L", (1, H), 0)
    for y in range(H):
        t = (y - top) / span
        grad.putpixel((0, y), int(255 * max(0.0, 1.0 - max(0.0, t) ** 0.85)))
    a = ImageChops.multiply(mask, grad.resize((W, H)))
    a = a.point(lambda v: int(v * alpha_top / 255))
    lay = rgba_layer((W, H), rgb)
    lay.putalpha(a)
    return blur(lay, blur_r)


def contour(pts, W, H, rgb, alpha, width, blur_r):
    lay = rgba_layer((W, H), rgb)
    ImageDraw.Draw(lay).line(pts, fill=tuple(rgb) + (alpha,), width=width, joint="curve")
    return blur(lay, blur_r)


def band(W, H, y0, y1, rgb, alpha, blur_r):
    lay = rgba_layer((W, H), rgb)
    ImageDraw.Draw(lay).rectangle([-W * 0.1, y0, W * 1.1, y1], fill=tuple(rgb) + (alpha,))
    return blur(lay, blur_r)


def ink_tuft(W, H, cx, cy, rx, ry, rgb, alpha, seed, count=24):
    """写意树团：淡墨块 + 顶部几笔轮廓 + 一根细干。"""
    lay = rgba_layer((W, H), rgb)
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed)
    for _ in range(count):
        ang = rnd.uniform(0, math.tau)
        rad = rnd.uniform(0, 1) ** 0.55
        x = cx + math.cos(ang) * rad * rx
        y = cy + math.sin(ang) * rad * ry * 0.9
        r = min(rx, ry) * rnd.uniform(0.16, 0.34)
        d.ellipse([x - r, y - r * 0.82, x + r, y + r * 0.82],
                  fill=tuple(rgb) + (rnd.randint(alpha // 3, alpha),))
    for _ in range(6):
        x0 = cx + rnd.uniform(-0.8, 0.8) * rx
        y0 = cy - ry * rnd.uniform(0.45, 0.95)
        d.line([(x0, y0), (x0 + rnd.uniform(-0.20, 0.20) * rx,
                           y0 - ry * rnd.uniform(0.05, 0.18))],
               fill=tuple(rgb) + (rnd.randint(70, 118),), width=max(1, int(W * 0.0016)))
    d.line([(cx, cy + ry * 0.30), (cx + rx * 0.05, cy + ry * 1.30)],
           fill=tuple(rgb) + (92,), width=max(2, int(W * 0.0026)))
    return lay


# ---------------------------------------------------------------- ink：水墨淡彩
def peak_ridge2(W, H, base_y, peaks, n=300):
    """不对称山峰：(px, 峰高, 左坡宽, 右坡宽, 圆度)。"""
    pts = []
    for i in range(n + 1):
        x = i / n * W
        y = base_y
        for (px, ph, pwl, pwr, rd) in peaks:
            dx = (x - px * W) / (pwl * W) if x < px * W else (x - px * W) / (pwr * W)
            if -1.0 < dx < 1.0:
                y = min(y, base_y - ph * H * ((1.0 - abs(dx)) ** rd))
        pts.append((x, y))
    return pts


def brush_ridge(pts, W, H, base_y, rgb, alpha_max, width_min, width_max, blur_r, seed=0):
    """按"离山脚的高度"给笔锋粗细：峰顶粗、两侧细，两遍叠压出墨味。"""
    lay = rgba_layer((W, H), rgb)
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed)
    hmax = max(base_y - p[1] for p in pts) or 1.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        h = (base_y - (y0 + y1) / 2) / hmax
        w = int(width_min + (width_max - width_min) * min(1.0, h))
        a = int(alpha_max * (0.55 + 0.45 * min(1.0, h)))
        d.line([(x0, y0), (x1, y1)], fill=tuple(rgb) + (min(255, a),), width=max(1, w))
    return blur(lay, blur_r)


def bg_ink(W, H, seed=3):
    """米家云山：上带留白云山，下带近坡，右缘树团。"""
    im = paper(W, H, tint=(248, 243, 233), mottle=(240, 234, 222), strength=17, seed=seed)

    # ── 上带（标题区）：云山 —— 低对比，压得住黑标题
    # 只留一层极淡的宣纸光泽，不做灰雾
    gl = rgba_layer((W, H), (252, 248, 238))
    ImageDraw.Draw(gl).ellipse([-W * 0.2, -H * 0.2, W * 0.7, H * 0.35], fill=(252, 248, 238, 40))
    im = Image.alpha_composite(im, blur(gl, W * 0.10))
    im = Image.alpha_composite(im, cloud(W, H, W * 0.80, H * 0.410, W * 0.30, H * 0.050,
                                         (214, 220, 222), 46, W * 0.035, seed=103, n=3))
    # 云里透出的两个山尖（只在右半，避开第一行标题的字身高度）
    tips = peak_ridge2(W, H, H * 0.442, [
        (0.755, 0.115, 0.15, 0.11, 1.25), (0.905, 0.088, 0.12, 0.10, 1.4)])
    im = Image.alpha_composite(im, wash(tips, W, H, (118, 134, 146), 84, W * 0.004, depth=0.11))
    im = Image.alpha_composite(im, brush_ridge(tips, W, H, H * 0.442, (58, 72, 86), 196,
                                               max(1, W // 900), max(2, W // 420),
                                               W * 0.0016, seed=111))
    # 云带：只压淡，不留横条
    im = Image.alpha_composite(im, band(W, H, H * 0.424, H * 0.470,
                                        (252, 248, 238), 96, W * 0.028))
    # 皴：峰下短斜笔
    cun = rgba_layer((W, H), (74, 88, 100))
    cd = ImageDraw.Draw(cun)
    rnd = random.Random(211)
    for (px, base) in [(0.755, 0.462), (0.905, 0.470)]:
        for _ in range(11):
            sx = (px + rnd.uniform(-0.045, 0.045)) * W
            sy = (base + rnd.uniform(0.004, 0.055)) * H
            ln = rnd.uniform(0.012, 0.026) * H
            ang = math.radians(rnd.uniform(62, 96))
            cd.line([(sx, sy), (sx + math.cos(ang) * ln, sy + math.sin(ang) * ln)],
                    fill=(74, 88, 100, rnd.randint(40, 78)), width=max(1, W // 900))
    im = Image.alpha_composite(im, blur(cun, W * 0.0014))

    # ── 下带（白板之后）：近山从左入画 + 坡 + 树团
    near = peak_ridge2(W, H, H * 0.905, [
        (-0.02, 0.075, 0.22, 0.26, 1.8), (0.30, 0.048, 0.16, 0.20, 1.9),
        (0.58, 0.030, 0.22, 0.26, 2.2), (0.86, 0.042, 0.18, 0.20, 2.0)])
    im = Image.alpha_composite(im, wash(near, W, H, (114, 130, 138), 70, W * 0.008, depth=0.10))
    im = Image.alpha_composite(im, brush_ridge(near, W, H, H * 0.905, (56, 70, 84), 200,
                                               max(1, W // 900), max(2, W // 500),
                                               W * 0.0018, seed=121))
    # 树团：右缘（人像站位）+ 左下（可见三角区）
    for (cx, cy, rx, ry, a, sd) in [(0.982, 0.688, 0.040, 0.052, 214, 41),
                                    (0.928, 0.756, 0.028, 0.034, 186, 43),
                                    (0.128, 0.975, 0.040, 0.030, 96, 47)]:
        im = Image.alpha_composite(im, blur(ink_tuft(W, H, W * cx, H * cy,
                                                     W * rx, H * ry, (68, 82, 92), a, seed=sd),
                                            W * 0.0020))
    # 苔点
    dots = rgba_layer((W, H), (92, 102, 86))
    dd = ImageDraw.Draw(dots)
    rnd = random.Random(57)
    for _ in range(10):
        x = rnd.uniform(W * 0.02, W * 0.46); y = rnd.uniform(H * 0.93, H * 0.99)
        r = rnd.uniform(W * 0.0026, W * 0.0055)
        dd.ellipse([x - r, y - r * 0.75, x + r, y + r * 0.75], fill=(82, 96, 100, 116))
    im = Image.alpha_composite(im, blur(dots, W * 0.0014))

    # 设色：石绿 + 极薄赭石
    tint = rgba_layer((W, H), (126, 146, 152))
    xd = ImageDraw.Draw(tint)
    xd.ellipse([-W * 0.30, H * 0.78, W * 0.70, H * 1.30], fill=(126, 146, 152, 26))
    xd.ellipse([W * 0.40, H * 0.86, W * 1.30, H * 1.30], fill=(188, 156, 120, 22))
    im = Image.alpha_composite(im, blur(tint, W * 0.080))

    im = add_grain(im.convert("RGB"), 8, 0.6).convert("RGBA")
    return im.convert("RGB")

STYLE_DOCS = {
    "ink": {
        "name": "国风水墨淡彩",
        "positioning": "宣纸 + 淡墨远山 + 极薄设色；安静、有文化底色",
        "best_for": ["方法", "复盘", "职场", "判断", "成长"],
        "theme": {"ink": "#2A251E", "ink2": "#564C3E", "cream": "#FAF5EA",
                  "accent": "#6E7F7A", "board_fill": "#FCF7EC", "board_head": "#F5EEDD",
                  "board_line": "#D9CCB4", "board_text": "#3E372C", "board_num": "#8E7A5C",
                  "board_sub": "#6E6455", "board_rowline": "#DED2BA",
                  "board_dots": ["#C9BCA4", "#C9BCA4", "#C9BCA4"], "veil": None},
        "font": "楷体（霞鹜文楷）",
    },
}


def place(src, dst):
    """优先硬链接（同一卷），省掉重复的大字体文件。"""
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def args_draw_bg():
    return "--draw-bg" in sys.argv


def build_pack(name, draw_bg=False):
    """默认只刷新 theme 和字体；背景/人像是模型产物，不许覆盖。"""
    out = STYLES / name
    out.mkdir(parents=True, exist_ok=True)
    if draw_bg:
        f = BG_FUNCS[name]
        for aspect, (W, H) in ASPECTS.items():
            f(W, H).save(out / f"bg-{aspect}.png")
            print(f"  {name}/bg-{aspect}.png {W}x{H}")
    else:
        print("  背景/人像保留现有文件（模型版）；确需重画加 --draw-bg")
    place(WENKAI, out / "font.ttf")
    place(WENKAI, out / "font_board.ttf")

    sj = out / "style.json"
    if sj.exists():
        try:
            cur = json.loads(sj.read_text())
        except Exception:
            cur = {}
        doc = dict(cur)
        doc.setdefault("name", STYLE_DOCS[name]["name"])
        doc["theme"] = STYLE_DOCS[name]["theme"]
        doc.setdefault("font", STYLE_DOCS[name]["font"])
        doc.setdefault("positioning", STYLE_DOCS[name]["positioning"])
        doc.setdefault("best_for", STYLE_DOCS[name]["best_for"])
    else:
        doc = STYLE_DOCS[name]
    sj.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print(f"  {name}: style.json / font 已就绪")


def main():
    targets = [x for x in sys.argv[1:] if not x.startswith("--")] or list(BG_FUNCS)
    for n in targets:
        print(f"[{n}]")
        build_pack(n, draw_bg=args_draw_bg())
    print("done")


if __name__ == "__main__":
    main()
