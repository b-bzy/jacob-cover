#!/usr/bin/env python3
"""白板几何体检：形状能不能上封面，不靠肉眼，靠这条命令。

用法：
    python3 tools/board_check.py <config.json> [--aspect 3x4] [--verbose]

检查项（每画幅各跑一遍）：
    1. 节点数 ≤ 7（一块白板一个关系，再多就读不完）
    2. 所有文字/框都在卡片内（x≥0、x+w≤白板宽、y≥窗口栏、y+h≤白板高）
    3. 框与框、框与说明文字不重叠
    4. 缩到成片尺寸后，最小字号 ≥ 12px（16:9 会从 2048 缩到 1280）
    5. 窗口栏非空（header 有值，或显式 chrome=false）

退出码：0 全过 / 3 有必修项 / 2 配置读不懂。
"""
import sys, json
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))
import layout            # noqa: E402
import diagram           # noqa: E402

MIN_FS = 12.0
MIN_OUT = {"4x3": 1.0, "3x4": 1.0, "16x9": 1280 / 2048}


def overlap(a, b, tol=2):
    return (a["x"] < b["x"] + b["w"] - tol and b["x"] < a["x"] + a["w"] - tol and
            a["y"] < b["y"] + b["h"] - tol and b["y"] < a["y"] + a["h"] - tol)


def check_aspect(cfg, aspect, verbose=False):
    board = cfg["board"]
    bw, bh = layout.board_size(aspect)
    problems, warns = [], []

    if board.get("type") != "diagram":
        if not board.get("header") and board.get("chrome", True):
            problems.append("窗口栏标题为空")
        return problems, warns, {}

    shape = board.get("shape", "funnel")
    if shape == "custom":
        img = Path(board["content"]["image"])
        if not img.exists():
            problems.append(f"custom 图不存在：{img}")
        return problems, warns, {"nodes": "n/a"}

    _, meta = diagram.generate(shape, board.get("content", {}), bw, bh,
                               SKILL / "styles" / cfg.get("style", "ghibli") / "font.ttf",
                               layout.THEME, return_meta=True,
                               fs_boost=(2048 / 1280 if aspect == "16x9" else 1.0))
    boxes = meta["boxes"]
    bar = int(bh * 0.135)
    scale = MIN_OUT[aspect]

    if meta["nodes"] > 7:
        problems.append(f"节点 {meta['nodes']} > 7，一块白板装不下一个关系")
    if not board.get("header") and board.get("chrome", True):
        problems.append("窗口栏标题为空")

    for b in boxes:
        if b["x"] < -1 or b["y"] < bar - 1 or b["x"] + b["w"] > bw + 1 or b["y"] + b["h"] > bh + 1:
            problems.append(f"出界：{b['text']!r} @ ({b['x']},{b['y']}) {b['w']}x{b['h']}")
        eff = b["fs"] * scale
        if eff < MIN_FS:
            warns.append(f"字太小：{b['text']!r} 成片约 {eff:.0f}px")
        if verbose:
            print(f"    {b['kind']:4s} {b['text']!r:28s} x={b['x']:5d} y={b['y']:4d} "
                  f"{b['w']:4d}x{b['h']:2d}  fs={b['fs']:.0f} → {eff:.0f}px")

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a["kind"] == "text" and b["kind"] == "text":
                continue
            if overlap(a, b):
                problems.append(f"重叠：{a['text']!r} ↔ {b['text']!r}")
    return problems, warns, {"nodes": meta["nodes"], "boxes": len(boxes)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__); sys.exit(2)
    cfg = json.loads(Path(args[0]).read_text())
    verbose = "--verbose" in sys.argv
    only = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--aspect=")), None)
    aspects = [only] if only else cfg.get("aspects", ["4x3", "3x4", "16x9"])

    bad = False
    for aspect in aspects:
        problems, warns, info = check_aspect(cfg, aspect, verbose)
        tag = "PASS" if not problems else "FAIL"
        print(f"[{aspect}] {tag}  节点={info.get('nodes')}  元素={info.get('boxes', '-')}")
        for w in warns:
            print(f"    ⚠ {w}")
        for p in problems:
            print(f"    ✗ {p}"); bad = True
    print("ALL PASS" if not bad else "HAS FAILURES")
    sys.exit(3 if bad else 0)


if __name__ == "__main__":
    main()
