#!/usr/bin/env python3
"""白板形态生成：按「关系」而非「条目」画白板。

引擎调用：
    diagram.generate(shape, content, bw, bh, font_path, theme=None) -> RGB Image

窗口栏（三个圆点 + 横条标题）不在这里画，由 layout.py 的 board_chrome 统一叠加，
保证图版白板和列表版白板是同一个模板。

颜色全部取自 styles/<名>/style.json 的 theme（缺省=宫崎骏），换风格包不用改本文件。

已实现形态：
    funnel  漏斗：入口→层层收窄→底部漏出（+ 两个侧支）
    split   分叉：一个源头 → 两条流向
    balance 天平：两头分量不对等
    arrows3 三支不等粗：线宽即占比
    loopline 串行流水线 + 验收回环（架构/闭环）
    custom  不自画，加载 content["image"] 并缩放到白板尺寸
其余形态（arrows3/metro/balance/steps）见 references/白板形态.md 画法。
"""
import math
from PIL import Image, ImageDraw, ImageFont

# 字号规则：全部以白板高 bh 为基准，换画幅/换风格都不用改数
FS = {"chip": 0.056, "band": 0.070, "band2": 0.064, "band3": 0.058,
      "side": 0.050, "side2": 0.046, "note": 0.038, "leak": 0.055, "footer": 0.048}

DEFAULT = {  # 与 layout.py 的 THEME 缺省值一致
    "fill": (255, 252, 246), "line": (224, 214, 198), "ink": (38, 33, 27),
    "ink2": (112, 102, 90), "num": (150, 118, 88),
}


def _hex(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def palette(theme):
    p = dict(DEFAULT)
    if theme:
        p["fill"] = _hex(theme["board_fill"])
        p["line"] = _hex(theme["board_line"])
        p["ink"] = _hex(theme["ink"])
        p["ink2"] = _hex(theme["ink2"])
    # 漏斗/框底色：纸张色往分隔线偏一点，保证和卡片底分得开
    a, b = p["fill"], p["line"]
    p["tint"] = tuple(int(a[i] * 0.78 + b[i] * 0.22) for i in range(3))
    return p


class _Pen:
    def __init__(self, im, bh, font_path, pal, fs_boost=1.0):
        self.im = im; self.d = ImageDraw.Draw(im); self.bh = bh
        self.fp = font_path; self.p = pal; self.boost = fs_boost
        self.boxes = []          # 供 tools/board_check.py 体检

    def _rec(self, kind, txt, x, y, w, h, size):
        self.boxes.append({"kind": kind, "text": txt, "x": int(x), "y": int(y),
                           "w": int(w), "h": int(h), "fs": int(size)})

    def f(self, ratio):
        return ImageFont.truetype(str(self.fp), max(9, int(ratio * self.bh * self.boost)))

    def chip(self, x, y, w, h, txt, ratio, border=2):
        p = self.p
        self.d.rounded_rectangle([x, y, x + w, y + h], radius=int(h * 0.30),
                                 fill=p["tint"], outline=p["line"], width=border)
        ft = self.f(ratio)
        self.d.text((x + w / 2, y + h / 2), txt, font=ft, fill=p["ink"], anchor="mm")
        self._rec("chip", txt, x, y, w, h, ratio * self.bh * self.boost)

    def arrow(self, x1, y1, x2, y2, wid):
        p = self.p
        self.d.line([x1, y1, x2, y2], fill=p["ink"], width=wid)
        a = math.atan2(y2 - y1, x2 - x1); L = wid * 4
        self.d.polygon([(x2, y2),
                        (x2 - L * math.cos(a - 0.45), y2 - L * math.sin(a - 0.45)),
                        (x2 - L * math.cos(a + 0.45), y2 - L * math.sin(a + 0.45))], fill=p["ink"])

    def dots(self, x1, x2, y, r, gap):
        x = x1
        while x < x2:
            self.d.ellipse([x, y - r, x + 2 * r, y + r], fill=self.p["line"]); x += gap

    def text(self, xy, txt, ratio, anchor="ma", color=None):
        ft = self.f(ratio)
        self.d.text(xy, txt, font=ft, fill=color or self.p["ink2"], anchor=anchor)
        w = self.d.textlength(txt, font=ft); h = ratio * self.bh * self.boost
        x, y = xy
        if anchor[0] == "m": x -= w / 2
        elif anchor[0] == "r": x -= w
        if anchor[1] == "m": y -= h / 2
        elif anchor[1] == "a": y -= h
        self._rec("text", txt, x, y, w, h, h)


def _funnel(p, W, H, c):
    pal = p.p
    top = c.get("top", ["C端用户", "B端企业"])[:2]
    bands = c.get("bands", ["模型厂商", "GPU / 卡", "芯片 · 半导体"])[:3]
    leak = c.get("leak") or {}
    side = (c.get("side") or [])[:2]

    cw, ch = 0.195 * W, 0.135 * H
    p.chip(0.245 * W, 0.030 * H, cw, ch, top[0], FS["chip"])
    p.chip(0.560 * W, 0.030 * H, cw, ch, top[1], FS["chip"])
    w_ar = max(2, int(0.008 * H))
    p.arrow(0.245 * W + cw * .5, 0.030 * H + ch, 0.400 * W, 0.215 * H, w_ar)
    p.arrow(0.560 * W + cw * .5, 0.030 * H + ch, 0.600 * W, 0.215 * H, w_ar)

    my, ty = 0.215 * H, 0.660 * H
    mx1, mx2, tx1, tx2 = 0.115 * W, 0.885 * W, 0.405 * W, 0.595 * W
    p.d.polygon([(mx1, my), (mx2, my), (tx2, ty), (tx1, ty)], fill=pal["tint"])
    p.d.line([(mx1, my), (mx2, my), (tx2, ty), (tx1, ty), (mx1, my)],
             fill=pal["line"], width=max(2, int(0.006 * H)))

    for i, (yf, txt) in enumerate(zip([0.300, 0.435, 0.570], bands)):
        y = yf * H
        t = (y - my) / (ty - my)
        xl = mx1 + (tx1 - mx1) * t; xr = mx2 + (tx2 - mx2) * t
        if i:
            p.d.line([(xl, y - 0.062 * H), (xr, y - 0.062 * H)], fill=pal["line"], width=2)
        p.text((0.5 * W, y - 0.020 * H), txt,
               (FS["band"], FS["band2"], FS["band3"])[i], anchor="mm", color=pal["ink"])

    if leak:
        ly = 0.600 * H
        hw, hh = 0.190 * W, 0.150 * H
        hx = 0.790 * W
        p.dots(0.610 * W, hx - 0.010 * W, ly, max(2, int(0.006 * H)), max(8, int(0.020 * W)))
        p.arrow(0.606 * W, ly, hx - 0.004 * W, ly, max(2, int(0.007 * H)))
        p.chip(hx, ly - hh * .5, hw, hh, leak.get("label", ""), FS["leak"])
        if leak.get("note"):
            # 右对齐到卡片内缘，避免长备注在 3x4 上被裁
            p.text((0.965 * W, ly + hh * .5 + 0.014 * H), leak["note"], FS["note"], anchor="rt")

    if side:
        aw, ah = 0.195 * W, 0.135 * H
        ay = 0.415 * H
        p.arrow(0.415 * W, ay + ah * .5, 0.230 * W, ay + ah * .5, max(2, int(0.007 * H)))
        p.chip(0.035 * W, ay, aw, ah, side[0].get("label", ""), FS["side"])
        if side[0].get("note"):
            p.text((0.035 * W + aw * .5, ay + ah + 0.014 * H), side[0]["note"], FS["note"], anchor="mt")
    if len(side) >= 2:
        zy = 0.760 * H
        p.arrow(0.415 * W, 0.705 * H, 0.230 * W, zy + 0.060 * H, max(2, int(0.007 * H)))
        p.chip(0.035 * W, zy, aw, ah, side[1].get("label", ""), FS["side2"])
        if side[1].get("note"):
            p.text((0.035 * W + aw * .5, zy + ah + 0.014 * H), side[1]["note"], FS["note"], anchor="mt")

    if c.get("footer"):
        # 宽画幅（4:3/16:9）底边很浅，结论句必须往内收，否则被卡片边缘切、还蹭人像
        if W / H >= 2.6:
            p.text((0.880 * W, 0.870 * H), c["footer"], FS["footer"], anchor="ra", color=pal["ink"])
        else:
            p.text((0.945 * W, 0.930 * H), c["footer"], FS["footer"], anchor="ra", color=pal["ink"])


def _split(p, W, H, c):
    pal = p.p
    p.chip(0.040 * W, 0.430 * H, 0.150 * W, 0.230 * H, c.get("root", "钱"), 0.088)
    for i, ln in enumerate((c.get("lanes") or [])[:2]):
        y_end = 0.290 * H if i == 0 else 0.720 * H
        y0 = 0.545 * H
        wid = max(3, int(0.012 * H))
        p.arrow(0.195 * W, y0, 0.300 * W, y_end, wid)
        p.arrow(0.300 * W, y_end, 0.555 * W, y_end, wid)
        p.chip(0.300 * W, y_end - 0.080 * H, 0.240 * W, 0.130 * H, ln.get("label", ""), 0.060)
        if ln.get("note"):
            p.text((0.420 * W, y_end + 0.120 * H), ln["note"], FS["note"], anchor="mt")
        if ln.get("end"):
            p.chip(0.575 * W, y_end - 0.085 * H, 0.235 * W, 0.135 * H, ln["end"], 0.050)
    if c.get("footer"):
        p.text((0.040 * W, 0.950 * H), c["footer"], 0.055, anchor="la", color=pal["ink"])


def _balance(p, W, H, c):
    """天平：两头分量不对等。左重（下沉），右轻（翘起）。"""
    pal = p.p
    left = c.get("left", {"label": "AI 富贵", "note": "模型·算力·估值"})
    right = c.get("right", {"label": "我的钱包", "note": "工资·存款"})
    cx = 0.5 * W
    base = 0.845 * H
    # 支点
    p.d.polygon([(cx - 0.055 * W, base), (cx + 0.055 * W, base), (cx, 0.600 * H)], fill=pal["tint"])
    p.d.line([(cx - 0.055 * W, base), (cx, 0.600 * H), (cx + 0.055 * W, base)], fill=pal["line"], width=2)
    # 横梁（左低右高）
    bx1, by1 = 0.175 * W, 0.560 * H
    bx2, by2 = 0.825 * W, 0.440 * H
    p.d.line([(bx1, by1), (bx2, by2)], fill=pal["ink"], width=max(3, int(0.009 * H)))
    p.d.ellipse([cx - 0.010 * W, 0.493 * H - 0.010 * W, cx + 0.010 * W, 0.493 * H + 0.010 * W],
                fill=pal["ink"])

    bw_, bh_ = 0.270 * W, 0.155 * H
    for side, (lx, top), data in (("l", (0.090 * W, 0.665 * H), left), ("r", (0.640 * W, 0.520 * H), right)):
        hang_x = lx + bw_ * 0.5
        beam_y = by1 + (by2 - by1) * ((hang_x - bx1) / (bx2 - bx1))
        p.d.line([(hang_x, beam_y), (hang_x, top)], fill=pal["line"], width=2)
        p.chip(lx, top, bw_, bh_, data.get("label", ""), 0.058)
        if data.get("note"):
            p.text((lx + bw_ * 0.5, top + bh_ + 0.040 * H), data["note"], FS["note"])

    if c.get("footer"):
        p.d.text((0.5 * W, 0.930 * H), c["footer"], font=p.f(FS["footer"]), fill=pal["ink"], anchor="ma")


def _arrows3(p, W, H, c):
    """三支不等粗：三条流向，线宽即占比。"""
    pal = p.p
    lanes = (c.get("lanes") or [])[:3]
    p.chip(0.040 * W, 0.430 * H, 0.150 * W, 0.200 * H, c.get("root", "钱"), 0.082)
    ys = [0.265, 0.505, 0.745]
    widths = [0.020, 0.013, 0.008]
    for i, (yf, wid) in enumerate(zip(ys, widths)):
        if i >= len(lanes):
            break
        ln = lanes[i]
        y = yf * H
        w_ = max(2, int(wid * H))
        p.arrow(0.200 * W, 0.530 * H, 0.520 * W, y, w_)
        p.arrow(0.520 * W, y, 0.600 * W, y, w_)
        p.chip(0.600 * W, y - 0.075 * H, 0.265 * W, 0.150 * H, ln.get("label", ""), 0.054)
        if ln.get("note"):
            p.text((0.600 * W, y + 0.115 * H), ln["note"], FS["note"], anchor="la")
    if c.get("footer"):
        p.d.text((0.955 * W, 0.930 * H), c["footer"], font=p.f(FS["footer"]), fill=pal["ink"], anchor="ra")



def _loopline(p, W, H, c):
    """串行流水线 + 回环：主线 6 个节点顺序推进，验收不达标回到生图节点重试。"""
    pal = p.p
    nodes = [str(x) for x in (c.get("nodes") or []) if str(x).strip()][:6]
    n = len(nodes)
    if n == 0:
        return
    margin = 0.025 * W
    gap = 0.045 * W if n >= 5 else 0.060 * W
    cw = (W - 2 * margin - gap * (n - 1)) / n
    ch = 0.27 * H
    y = 0.14 * H
    cy = y + ch / 2
    xs = [margin + i * (cw + gap) for i in range(n)]
    w_ar = max(2, int(0.007 * H))
    for i, (x, label) in enumerate(zip(xs, nodes)):
        p.chip(x, y, cw, ch, label, 0.052)
        p.text((x + cw / 2, y - 0.040 * H), str(i + 1), 0.042, anchor="mm", color=pal["num"])
        if i:
            p.arrow(xs[i - 1] + cw, cy, x - 0.002 * W, cy, w_ar)
    loop = c.get("loop") or {}
    try:
        fi = int(loop.get("from", n - 2))
        ti = int(loop.get("to", 2))
    except Exception:
        fi, ti = n - 2, 2
    if n >= 5 and 0 <= ti < fi < n:
        x1 = xs[fi] + cw / 2
        x2 = xs[ti] + cw / 2
        y0 = y + ch
        yl = y0 + 0.145 * H
        wid = max(2, int(0.006 * H))
        p.d.line([(x1, y0), (x1, yl), (x2, yl)], fill=pal["ink2"], width=wid)
        L = max(8, int(0.032 * H))
        p.d.polygon([(x2, y0), (x2 - L * 0.55, y0 + L * 0.9), (x2 + L * 0.55, y0 + L * 0.9)],
                    fill=pal["ink2"])
        lab = loop.get("label", "不达标 · 反馈重试")
        if lab:
            p.text((0.5 * (x1 + x2), yl - 0.058 * H), str(lab), 0.042, anchor="mm", color=pal["ink2"])
    footer = c.get("footer")
    if footer:
        # 左下结论：避开右下人像，3:4 也不被压住
        p.text((0.045 * W, 0.955 * H), footer, FS["footer"], anchor="la", color=pal["ink"])


SHAPES = {"funnel": _funnel, "split": _split, "balance": _balance, "arrows3": _arrows3, "loopline": _loopline}



def generate(shape, content, bw, bh, font_path, theme=None, return_meta=False, fs_boost=1.0):
    """画布尺寸必须等于白板尺寸；顶部 13.5% 留给窗口栏，内容画在下面。
    fs_boost：成片会缩小的画幅（16:9 从 2048 缩到 1280）要放大字号，否则成片字太小。"""
    if shape == "custom":
        return Image.open(content["image"]).convert("RGB").resize((bw, bh), Image.LANCZOS)
    if shape not in SHAPES:
        raise SystemExit(f"diagram: 未知形态 {shape!r}，可用：{list(SHAPES) + ['custom']}")
    pal = palette(theme)
    bar = int(bh * 0.135)
    body = Image.new("RGB", (bw, bh - bar), pal["fill"])
    pen = _Pen(body, bh - bar, font_path, pal, fs_boost)
    SHAPES[shape](pen, bw, bh - bar, content or {})
    im = Image.new("RGB", (bw, bh), pal["fill"])
    im.paste(body, (0, bar))
    if return_meta:
        boxes = [{"kind": b["kind"], "text": b["text"], "x": b["x"], "y": b["y"] + bar,
                  "w": b["w"], "h": b["h"], "fs": b["fs"]} for b in pen.boxes]
        return im, {"boxes": boxes, "nodes": sum(1 for b in boxes if b["kind"] == "chip")}
    return im
