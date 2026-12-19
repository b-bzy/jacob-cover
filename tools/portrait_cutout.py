#!/usr/bin/env python3
"""人像纯抠图：只留人物轮廓，去掉白底/米底/纸纹/水彩溅射。

与旧 cut_white 的区别（旧版会留下矩形色块，因为背景不是纯白、边缘有阴影）：
  1. 背景色取"外圈环带"中位数，不是四角（人物可能占角）
  2. 容差自适应：按外圈距离分布放大，能吃掉米白/纸纹/淡雾气
  3. 从**每条边的每个像素**开始泛洪（旧版每隔 4px 且只播近白点 → 漏播就留下矩形）
  4. 多轮递增容差（20→35→50→65），只往与当前背景连通的地方扩，不侵入人物内部
  5. 只保留最大前景块（去掉水彩溅射、孤立白斑）
  6. alpha 腐蚀 2px + 羽化 1.2px（吃白边）
  7. 边缘去白：alpha 半透明处把 RGB 往内侧不透明像素拉，消除白边光晕
  8. 最后按 alpha bbox 裁紧（留 1.5% 边距）

用法：
  python3 tools/portrait_cutout.py --in styles/<包>/_portrait_raw.png --out styles/<包>/portrait.png
  python3 tools/portrait_cutout.py --in a.png --out b.png --report
"""
import argparse
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def _bg_color(a):
    H, W, _ = a.shape
    k = max(6, int(min(W, H) * 0.025))
    ring = np.concatenate([a[:k].reshape(-1, 3), a[-k:].reshape(-1, 3),
                           a[:, :k].reshape(-1, 3), a[:, -k:].reshape(-1, 3)])
    return np.median(ring, axis=0)



def _bg_field(a, scale=4, iters=90):
    """用边缘像素向内扩散，估出一张平滑的「背景色场」（处理渐变/影棚底），再拿它做距离。"""
    H, W, _ = a.shape
    sw, sh = max(8, W // scale), max(8, H // scale)
    small = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((sw, sh), Image.BILINEAR)).astype(np.float32)
    known = np.zeros((sh, sw), bool)
    known[0, :] = known[-1, :] = True
    known[:, 0] = known[:, -1] = True
    vals = small.copy()
    for _ in range(iters):
        up = np.roll(vals, 1, 0); up[0] = vals[0]
        dn = np.roll(vals, -1, 0); dn[-1] = vals[-1]
        lf = np.roll(vals, 1, 1); lf[:, 0] = vals[:, 0]
        rt = np.roll(vals, -1, 1); rt[:, -1] = vals[:, -1]
        avg = (up + dn + lf + rt) / 4
        newly = (~known) & (np.roll(known, 1, 0) | np.roll(known, -1, 0) |
                            np.roll(known, 1, 1) | np.roll(known, -1, 1))
        vals[newly] = avg[newly]
        known |= newly
        if known.all():
            break
    field = np.asarray(Image.fromarray(vals.astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.int16)
    return field


def _flood(dist, seed_all, tol):
    """从边缘与当前背景连通处泛洪；返回访问位图。"""
    H, W = dist.shape
    vis = np.zeros((H, W), bool)
    dq = deque()
    bgish = (dist <= tol) & (grad <= gth)
    for x in range(W):
        for y in (0, H - 1):
            if bgish[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if bgish[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    if seed_all:
        # 边缘有阴影/渐变时：把边缘一圈先整体标成背景种子，避免漏播导致矩形残留
        for x in range(W):
            for y in (0, 1, H - 2, H - 1):
                if not vis[y, x]:
                    vis[y, x] = True; dq.append((y, x))
        for y in range(H):
            for x in (0, 1, W - 2, W - 1):
                if not vis[y, x]:
                    vis[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and bgish[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True; dq.append((ny, nx))
    return vis


def _largest_component(fg):
    """只保留最大连通前景块，返回布尔图。"""
    H, W = fg.shape
    lab = np.zeros((H, W), np.int32)
    best_id, best_size, cur = 0, 0, 0
    step = 3
    for sy in range(0, H, step):
        for sx in range(0, W, step):
            if not fg[sy, sx] or lab[sy, sx]:
                continue
            cur += 1
            size = 0
            q = deque([(sy, sx)])
            lab[sy, sx] = cur
            while q:
                y, x = q.popleft(); size += 1
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < H and 0 <= nx < W and fg[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = cur; q.append((ny, nx))
            if size > best_size:
                best_id, best_size = cur, size
    return (lab == best_id) if best_id else fg


def _decontaminate(rgb, alpha):
    """边缘去白：半透明像素的 RGB 用 3px 内侧不透明像素替换，去掉白边光晕。"""
    H, W = alpha.shape
    solid = alpha >= 245
    if not solid.any():
        return rgb
    # 内侧膨胀：把不透明像素的颜色向外扩散 3px
    src = rgb.astype(np.float32).copy()
    have = solid.copy()
    for _ in range(3):
        new = have.copy()
        col = src.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ys = slice(max(0, dy), H + min(0, dy))
            yd = slice(max(0, -dy), H + min(0, -dy))
            xs = slice(max(0, dx), W + min(0, dx))
            xd = slice(max(0, -dx), W + min(0, -dx))
            take = have[ys, xs] & ~have[yd, xd]
            col[yd, xd][take] = src[ys, xs][take]
            new[yd, xd] |= take
        src, have = col, new
    edge = (alpha > 8) & (alpha < 245)
    out = rgb.astype(np.float32)
    out[edge] = src[edge]
    return out.astype(np.uint8)



def _trim_edge_halo(rgb, alpha, band=0.005):
    """画布边缘的白边残角：靠近边框的不透明近白像素视为背景残留，直接清零。
    人物真身接触边缘时是肤色/衣色，不会是大面积纯白。"""
    H, W = alpha.shape
    k = max(4, int(min(W, H) * band))
    near = (rgb.min(axis=2) >= 234)
    edge = np.zeros((H, W), bool)
    edge[:k, :] = True; edge[-k:, :] = True; edge[:, :k] = True; edge[:, -k:] = True
    kill = edge & near & (alpha > 0)
    if kill.any():
        alpha = alpha.copy()
        alpha[kill] = 0
    return alpha

def cut(src: Path, dst: Path, tol_base: int = 34, verbose: bool = False, gth: int = 22):
    """单轮泛洪：种子 = 边缘 d<=tol 的像素 + 四角 2% 区；只沿 d<=tol 扩。
    不做"整圈边缘强制当背景"，否则贴身人像（半身触底）会被吃掉。"""
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    H, W, _ = a.shape
    bg = _bg_color(a)
    dist = np.abs(a - bg).max(axis=2).astype(np.int16)
    # 边缘屏障：轮廓处梯度大，不让泛洪穿过去（这样浅色衣服不会被误吃）
    gray = np.asarray(Image.fromarray(a.astype(np.uint8)).convert("L")).astype(np.int16)
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    grad = np.maximum(gx, gy)

    seeds = np.zeros((H, W), bool)
    tol = tol_base
    # 四角 2% 方块一定当背景种子
    k = max(4, int(min(W, H) * 0.02))
    for ys, xs in ((slice(0, k), slice(0, k)), (slice(0, k), slice(W - k, W)),
                   (slice(H - k, H), slice(0, k)), (slice(H - k, H), slice(W - k, W))):
        seeds[ys, xs] = True
    # 边缘上接近背景色的像素
    for x in range(W):
        for y in (0, H - 1):
            if dist[y, x] <= tol and grad[y, x] <= gth:
                seeds[y, x] = True
    for y in range(H):
        for x in (0, W - 1):
            if dist[y, x] <= tol and grad[y, x] <= gth:
                seeds[y, x] = True

    vis = seeds.copy()
    dq = deque(zip(*np.nonzero(seeds)))
    dq = deque((int(y), int(x)) for y, x in zip(*np.nonzero(seeds)))
    bgish = (dist <= tol) & (grad <= gth)
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and bgish[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True; dq.append((ny, nx))

    fg = ~vis
    fg = _largest_component(fg)
    alpha = np.where(fg, 255, 0).astype(np.uint8)

    alpha = _trim_edge_halo(np.asarray(im), alpha)
    am = Image.fromarray(alpha)
    am = am.filter(ImageFilter.MinFilter(3))
    am = am.filter(ImageFilter.MinFilter(3))
    am = am.filter(ImageFilter.GaussianBlur(1.2))
    alpha2 = np.asarray(am)

    rgb2 = _decontaminate(np.asarray(im), alpha2)
    out = Image.fromarray(rgb2).convert("RGBA")
    out.putalpha(Image.fromarray(alpha2))

    bb = out.getchannel("A").getbbox()
    if bb:
        m = max(4, int(min(out.size) * 0.015))
        out = out.crop((max(0, bb[0] - m), max(0, bb[1] - m),
                        min(out.width, bb[2] + m), min(out.height, bb[3] + m)))
    out.save(dst)

    if verbose:
        oa = np.asarray(out.getchannel("A"))
        orr = np.asarray(out.convert("RGB")).astype(int)
        op = oa > 200
        nearwhite = (orr.min(axis=2) >= 236) & op
        print(f"  bg={bg.astype(int).tolist()} 尺寸={out.size} 不透明={op.mean()*100:.1f}% "
              f"近白={nearwhite.sum()/max(op.sum(),1)*100:.1f}% "
              f"底行={int((oa[-1]>200).sum())} 右列={int((oa[:,-1]>200).sum())}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", type=Path, required=True)
    ap.add_argument("--out", dest="dst", type=Path, required=True)
    ap.add_argument("--tol", type=int, default=26)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    cut(a.src, a.dst, a.tol, a.report)


if __name__ == "__main__":
    main()
