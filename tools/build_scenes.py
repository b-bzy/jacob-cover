#!/usr/bin/env python3
"""生成场景背景（程序化绘制，同一套宫崎骏水彩语言，只换场景）。

产物：styles/<style>/scenes/<scene>/bg-{4x3,3x4,16x9}.png + scenes.json

构图硬约束（与封面版式配套）：
  1. 标题区（上半部、左上 90% 宽）保持低对比、浅色，不许重树干/山体压字
  2. 右下角留一块"落脚地"（草坡/礁石/水面边），人像站上去不悬空
  3. 地平线压在下三分之一，天空占一半以上
  4. 每张都加纸感与颗粒，跟 ghibli 包同一质感

用法：
  python3 build_scenes.py                 # 全部
  python3 build_scenes.py sea-island      # 只生成一个
"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
sys.path.insert(0, str(HERE))
import build_style_packs as bp   # 复用云/山脊/淡彩/颗粒等基元

ASPECTS = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}

SKY_TOP = (176, 205, 226); SKY_LOW = (244, 232, 205)
SEA = (126, 158, 158); SEA_DEEP = (96, 128, 132)
GRASS = (205, 217, 168); GRASS_DK = (159, 176, 122)
TREE_DK = (120, 140, 98); TREE = (146, 166, 118)
STONE = (176, 170, 158)


def over(base, layer):
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def sky_grad(W, H, top, low, horizon=0.62):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    horizon = horizon * H
    for y in range(H):
        t = min(1.0, y / horizon) ** 0.85
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + low[i] * t) for i in range(3)))
    return im


def compose(scene, W, H, seed):
    rnd = random.Random(seed)

    if scene == "sea-island":
        base = sky_grad(W, H, SKY_TOP, SKY_LOW, 0.58)
        hz = int(H * 0.58)
        base = over(base, bp.band(W, H, hz, H, SEA, 205, W * 0.010))
        base = over(base, bp.band(W, H, hz + H * 0.11, H, SEA_DEEP, 110, W * 0.030))
        ridge = bp.peak_ridge(W, H, hz + H * 0.010, [(0.80, 0.085, 0.15, 1.5), (0.90, 0.11, 0.10, 1.3)], 260)
        base = over(base, bp.wash(ridge, W, H, STONE, 190, W * 0.006, 0.09))
        for i in range(4):
            base = over(base, bp.cloud(W, H, rnd.uniform(0.12, 0.88) * W, rnd.uniform(0.10, 0.40) * H,
                                       rnd.uniform(0.12, 0.24) * W, rnd.uniform(0.035, 0.085) * H,
                                       (255, 252, 244), rnd.randint(24, 48), W * 0.018, seed + i, 6))
        d = ImageDraw.Draw(base)                      # 海面反光
        for _ in range(20):
            y = hz + rnd.uniform(0.02, 0.36) * H
            x = rnd.uniform(0.28, 0.96) * W
            L = rnd.uniform(0.03, 0.10) * W
            d.line([(x, y), (x + L, y)], fill=(250, 246, 232), width=max(1, int(W * 0.0016)))

    elif scene == "forest-glade":
        base = sky_grad(W, H, (198, 214, 220), (240, 234, 208), 0.50)
        for i in range(9):                            # 远树团
            cx = rnd.uniform(-0.05, 1.05) * W
            r = rnd.uniform(0.08, 0.16) * W
            lay = bp.rgba_layer((W, H), TREE_DK)
            ImageDraw.Draw(lay).ellipse([cx - r, H * 0.50 - r * 0.6, cx + r, H * 0.50 + r * 1.2],
                                        fill=TREE_DK + (52,))
            base = over(base, bp.blur(lay, W * 0.02))
        for cx in (-0.03, 1.03):                      # 近景树冠压两侧
            for k in range(3):
                r = rnd.uniform(0.13, 0.21) * W
                base = over(base, bp.cloud(W, H, cx * W + (0.07 * W if cx < 0 else -0.07 * W),
                                           rnd.uniform(0.72, 0.93) * H, r, r * 0.8,
                                           TREE, rnd.randint(110, 190), W * 0.008, seed + 10 + k, 5))
        base = over(base, bp.band(W, H, int(H * 0.80), H, GRASS, 200, W * 0.02))
        base = over(base, bp.band(W, H, int(H * 0.90), H, GRASS_DK, 140, W * 0.04))

    elif scene == "sky-birds":
        base = sky_grad(W, H, (168, 200, 226), (250, 236, 210), 0.74)
        for i in range(5):
            base = over(base, bp.cloud(W, H, rnd.uniform(0.10, 0.90) * W, rnd.uniform(0.12, 0.50) * H,
                                       rnd.uniform(0.14, 0.28) * W, rnd.uniform(0.045, 0.09) * H,
                                       (255, 253, 246), rnd.randint(32, 66), W * 0.016, seed + i, 7))
        ridge = bp.peak_ridge(W, H, int(H * 0.82), [(0.30, 0.045, 0.30, 1.8), (0.72, 0.06, 0.34, 1.6)], 300)
        base = over(base, bp.wash(ridge, W, H, (170, 182, 168), 140, W * 0.004, 0.08))
        d = ImageDraw.Draw(base)                      # 飞鸟
        for bx, by, s in [(0.30, 0.24, 1.0), (0.355, 0.205, 0.8), (0.405, 0.255, 0.7)]:
            w = 0.020 * W * s; x, y = bx * W, by * H
            wd = max(2, int(W * 0.0012))
            d.arc([x - w, y - w * 0.5, x, y + w * 0.5], 200, 340, fill=(70, 64, 56), width=wd)
            d.arc([x, y - w * 0.5, x + w, y + w * 0.5], 200, 340, fill=(70, 64, 56), width=wd)

    elif scene == "rain-town":
        base = sky_grad(W, H, (150, 168, 176), (212, 210, 198), 0.56)
        ridge = bp.peak_ridge(W, H, int(H * 0.60), [(0.20, 0.10, 0.30, 1.5), (0.80, 0.12, 0.28, 1.4)], 280)
        base = over(base, bp.wash(ridge, W, H, (150, 158, 150), 120, W * 0.006, 0.12))
        d = ImageDraw.Draw(base)                      # 町屋剪影
        for _ in range(14):
            x = rnd.uniform(-0.02, 1.0) * W
            w = rnd.uniform(0.05, 0.11) * W; h = rnd.uniform(0.06, 0.13) * H
            y = H * 0.66 - h
            d.rectangle([x, y, x + w, H * 0.67], fill=(112, 110, 102))
            d.polygon([(x - w * 0.12, y), (x + w * 1.12, y), (x + w * 0.5, y - h * 0.55)], fill=(92, 90, 86))
        lay = bp.rgba_layer((W, H), (242, 244, 240))  # 雨
        ld = ImageDraw.Draw(lay)
        for _ in range(int(W * 0.5)):
            x = rnd.uniform(-0.1, 1.1) * W; y = rnd.uniform(0, 1.0) * H
            L = rnd.uniform(0.02, 0.06) * H
            ld.line([(x, y), (x - L * 0.35, y + L)],
                    fill=(242, 244, 240, rnd.randint(16, 40)), width=max(1, int(W * 0.0012)))
        base = over(base, bp.blur(lay, 0.6))

    elif scene == "night-moon":
        base = sky_grad(W, H, (44, 58, 84), (120, 126, 140), 0.64)
        mx, my, mr = 0.74 * W, 0.20 * H, 0.050 * W
        base = over(base, bp.cloud(W, H, mx, my, mr * 2.4, mr * 2.4, (250, 243, 214), 34, W * 0.03, seed, 4))
        d = ImageDraw.Draw(base)
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(250, 243, 214))
        for i in range(3):
            base = over(base, bp.cloud(W, H, rnd.uniform(0.10, 0.90) * W, rnd.uniform(0.32, 0.56) * H,
                                       rnd.uniform(0.14, 0.26) * W, rnd.uniform(0.03, 0.055) * H,
                                       (226, 228, 236), rnd.randint(18, 40), W * 0.02, seed + i, 6))
        ridge = bp.peak_ridge(W, H, int(H * 0.80), [(0.22, 0.10, 0.34, 1.5), (0.78, 0.13, 0.30, 1.4)], 300)
        base = over(base, bp.wash(ridge, W, H, (58, 66, 78), 185, W * 0.006, 0.13))
        base = over(base, bp.band(W, H, int(H * 0.94), H, (70, 78, 88), 170, W * 0.03))

    else:
        raise SystemExit(f"未知场景 {scene}")

    return bp.add_grain(base, 8, 0.4)


SCENES = {
    "sea-island":    {"name": "海岛 · 海平线", "mood": "远方/出海/分配", "ground": "右下礁石水面"},
    "forest-glade":  {"name": "林间空地",      "mood": "成长/方法/稳",   "ground": "两侧树冠+草坡"},
    "sky-birds":     {"name": "晴空 · 飞鸟",    "mood": "开阔/趋势/轻",   "ground": "远山一线"},
    "rain-town":     {"name": "雨中町屋",      "mood": "下行/压力/怀旧", "ground": "屋顶线"},
    "night-moon":    {"name": "夜 · 月与远山",  "mood": "凝重/长线/结论", "ground": "暗坡"},
}


def main():
    targets = sys.argv[1:] or list(SCENES)
    reg = {}
    for scene in targets:
        out = STYLES / "ghibli" / "scenes" / scene
        out.mkdir(parents=True, exist_ok=True)
        for aspect, (W, H) in ASPECTS.items():
            compose(scene, W, H, seed=sum(map(ord, scene)) % 97).save(out / f"bg-{aspect}.png")
        reg[scene] = SCENES[scene]
        print(f"  scenes/{scene}: 3 张")
    rp = STYLES / "ghibli" / "scenes" / "scenes.json"
    doc = json.loads(rp.read_text()) if rp.exists() else {}
    doc.setdefault("scenes", {}).update(reg)
    doc["rule"] = "一条视频选一个场景，看内容气质；不与上一条重复"
    rp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print("saved", rp)


if __name__ == "__main__":
    main()
