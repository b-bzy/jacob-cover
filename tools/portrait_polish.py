#!/usr/bin/env python3
"""人像打磨：白底抠像（只留最大连通块，去掉碎白斑）+ 锐化 + 提对比，修"水墨人像发虚"。

用法：
  python3 tools/portrait_polish.py --in styles/guohua/_portrait_raw.png --out styles/guohua/portrait.png
  python3 tools/portrait_polish.py --in x.png --out y.png --wash-color "#F6EFE2" --wash 0.18
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from collections import deque


def cut_bg(im: Image.Image, tol: int = 18) -> Image.Image:
    """按四角色泛洪去底，且只保留最大连通块（去掉零散白斑）。"""
    rgb = im.convert("RGB")
    w0, h0 = rgb.size
    inset = int(min(w0, h0) * 0.02)
    rgb = rgb.crop((inset, inset, w0 - inset, h0 - inset))
    a = np.asarray(rgb).astype(np.int16)
    H, W, _ = a.shape
    k = max(8, int(min(W, H) * 0.06))
    bg = np.median(np.concatenate([
        a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
        a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)]), axis=0)
    near = np.abs(a - bg).max(axis=2) <= tol

    vis = np.zeros((H, W), bool)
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

    fg = ~vis
    # 只保留最大连通块
    lab = np.zeros((H, W), np.int32)
    best_id, best_size, cur = 0, 0, 0
    for sy in range(0, H, 12):
        for sx in range(0, W, 12):
            if not fg[sy, sx] or lab[sy, sx]:
                continue
            cur += 1
            size = 0
            q = deque([(sy, sx)])
            lab[sy, sx] = cur
            while q:
                y, x = q.popleft()
                size += 1
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < H and 0 <= nx < W and fg[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = cur; q.append((ny, nx))
            if size > best_size:
                best_id, best_size = cur, size
    keep = (lab == best_id) if best_id else fg
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    am = Image.fromarray(alpha).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    out = rgb.convert("RGBA")
    out.putalpha(am)
    bb = out.getchannel("A").getbbox()
    return out.crop(bb) if bb else out


def polish(im: Image.Image, contrast=1.12, sharp=140, sat=1.04) -> Image.Image:
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    rgb = im.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    rgb = ImageEnhance.Color(rgb).enhance(sat)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=2, percent=int(sharp), threshold=2))
    out = rgb.convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", type=Path, required=True)
    ap.add_argument("--out", dest="dst", type=Path, required=True)
    ap.add_argument("--contrast", type=float, default=1.12)
    ap.add_argument("--sharp", type=float, default=140)
    ap.add_argument("--sat", type=float, default=1.04)
    a = ap.parse_args()
    im = Image.open(a.src)
    if im.mode != "RGBA" or im.getchannel("A").getextrema()[0] > 8:
        im = cut_bg(im)
    im = polish(im, a.contrast, a.sharp, a.sat)
    a.dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(a.dst)
    print(f"  -> {a.dst} {im.size}")


if __name__ == "__main__":
    main()
