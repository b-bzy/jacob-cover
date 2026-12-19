#!/usr/bin/env python3
"""背景调色：把底图某一带压暗/提亮（不改构图、不重生成，省额度）。

典型用法：未来主义那块很亮的金属地面 → 把底部压暗一档。

  python3 tools/bg_tone.py --dir styles/futurism --aspects 3x4,4x3,16x9 \
      --bottom 0.42 --mask-start 0.52

参数：
  --bottom     底部最大压暗强度（0–0.9，0.42 ≈ 压掉 42% 亮度）
  --mask-start 从画布高度的哪一比例开始压（0.52 = 下半部分开始）
  --top        顶部压暗强度（默认 0）
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def darken(im: Image.Image, bottom: float, mask_start: float, top: float = 0.0) -> Image.Image:
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    H, W, _ = rgb.shape
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    # 底部：mask_start 以下线性加深
    k_bottom = np.clip((y - mask_start) / max(1e-6, 1 - mask_start), 0, 1) ** 1.25 * bottom
    # 顶部：可选
    k_top = np.clip((mask_start - y) / max(1e-6, mask_start), 0, 1) * top
    k = (1 - k_bottom) * (1 - k_top)
    out = rgb * k[:, :, None]
    # 底部更偏冷一点（压暗同时去暖，避免变脏）
    cool = np.clip((y - mask_start) / max(1e-6, 1 - mask_start), 0, 1) * bottom * 0.18
    c1 = (1 - cool)[:, :, None]
    c2 = (1 - cool * 0.55)[:, :, None]
    out[:, :, 0:1] *= c1
    out[:, :, 1:2] *= c2
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True, help="风格包目录（改它的 bg-*.png）")
    ap.add_argument("--aspects", default="4x3,3x4,16x9")
    ap.add_argument("--bottom", type=float, default=0.42)
    ap.add_argument("--mask-start", type=float, default=0.52)
    ap.add_argument("--top", type=float, default=0.0)
    ap.add_argument("--backup", action="store_true", help="先备份为 *.orig.png")
    a = ap.parse_args()
    for asp in [x.strip() for x in a.aspects.split(",") if x.strip()]:
        p = a.dir / f"bg-{asp}.png"
        if not p.exists():
            print(f"  [skip] {p}")
            continue
        if a.backup and not (a.dir / f"bg-{asp}.orig.png").exists():
            Image.open(p).save(a.dir / f"bg-{asp}.orig.png")
        im = Image.open(p)
        darken(im, a.bottom, a.mask_start, a.top).save(p)
        print(f"  [tone] {p}  底部 -{int(a.bottom*100)}%  起点 {a.mask_start}")


if __name__ == "__main__":
    main()
