#!/usr/bin/env python3
"""config 体检 + 只补缺：把缺的字段/资产补上，把坏引用摘掉，绝不改写已有内容。

规则（与 oil-cover 同一套思路）：
- 只补缺，不叠加：字段已有值就原样保留，不"顺手优化"。
- 幂等：同一份 config 跑两遍，第二遍 notes 为空、文件不变。
- 每次补了什么写进 guard_notes.json，排障不用猜。

用法：
  python3 tools/guard.py config.json              # 体检并回写 config
  python3 tools/guard.py config.json --notes out/guard_notes.json
  python3 tools/guard.py config.json --check      # 只报不改
"""
import argparse, json, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import match_logos  # noqa: E402

ASPECTS = ("4x3", "3x4", "16x9")


def _note(notes, field, action, reason):
    notes.append({"field": field, "action": action, "reason": reason})


def _title_lines(title):
    if isinstance(title, list) and title:
        return [str(t).strip() for t in title if str(t).strip()]
    if isinstance(title, str) and title.strip():
        value = title.strip()
        for sep in ("|", "｜", "\n"):
            if sep in value:
                return [p.strip() for p in value.split(sep) if p.strip()]
        return [value]
    return []


def apply(cfg, *, style_root=None, check=False):
    """返回 (cfg, notes)。check=True 时不修改传入的 cfg。"""
    import copy
    cfg = copy.deepcopy(cfg) if check else cfg
    notes = []
    style_root = Path(style_root or (SKILL / "styles"))

    cfg.setdefault("aspects", list(ASPECTS))
    if cfg["aspects"] != list(ASPECTS):
        _note(notes, "aspects", "keep", f'自定义画幅 {cfg["aspects"]}')
    cfg.setdefault("output_dir", "03_封面文件")
    cfg.setdefault("icons", [])

    # 风格包
    style = cfg.get("style", "ghibli")
    # random / auto 是「待选」标记，不是包名：不要当成不存在的包回退成 ghibli
    if str(style).lower() in ("random", "auto"):
        _note(notes, "style", "keep", f"style={style} 是待选标记，交给 pick_style 决定")
    elif not (style_root / style / "style.json").exists() and not (style_root / style).is_dir():
        cfg["style"] = "ghibli"
        _note(notes, "style", "fallback", f"风格包 {style} 不存在，回退 ghibli")
        style = "ghibli"

    # 场景：指定但缺图就摘掉，不静默回退（引擎会 warn）
    scene = cfg.get("scene")
    if scene:
        sd = style_root / style / "scenes" / str(scene)
        missing = [a for a in cfg["aspects"] if not (sd / f"bg-{a}.png").exists()]
        if missing:
            cfg.pop("scene", None)
            _note(notes, "scene", "remove", f"场景 {scene} 缺 {'/'.join(missing)}，已摘除")

    # 标题：只做断行，不改字
    lines = _title_lines(cfg.get("title"))
    if not lines:
        _note(notes, "title", "missing", "没有标题；封面无法开画，必须人工给")
    elif lines != cfg.get("title"):
        if isinstance(cfg.get("title"), str):
            _note(notes, "title", "split", "标题是字符串，按分隔符断行（未改字）")
        cfg["title"] = lines
    raw = cfg.get("title_raw")
    if raw and "".join(lines) != "".join(str(raw).split()):
        _note(notes, "title", "error", "title 与 title_raw 不一致：标题被改写过，必须还原")

    # 白板
    board = cfg.get("board")
    if not isinstance(board, dict):
        board = {"type": "list", "header": "", "rows": []}
        cfg["board"] = board
        _note(notes, "board", "default", "没有 board 段，补 list 骨架")
    btype = board.get("type", "list")
    try:
        evidence_enabled = bool(json.loads((SKILL / "state.json").read_text(encoding="utf-8")).get("evidence_enabled", True))
    except Exception:
        evidence_enabled = True
    if btype == "evidence" and not evidence_enabled:
        raise SystemExit("抽帧/证据白板已禁用（state.json evidence_enabled=false）；请改用 diagram/list 矢量图。")
    if btype not in ("list", "diagram", "image", "evidence"):
        board["type"] = "list"
        _note(notes, "board.type", "fallback", f"未知形态 {btype}，回退 list")
    if btype == "list":
        board.setdefault("rows", [])
        if len(board["rows"]) < 2:
            _note(notes, "board.rows", "missing", "list 白板少于 2 行，需人工补内容")
    if btype == "diagram" and not board.get("shape"):
        board["shape"] = "funnel"
        _note(notes, "board.shape", "default", "关系图未给 shape，默认 funnel")
    if btype in ("image", "evidence") and not (board.get("image") or board.get("images")):
        _note(notes, "board.image", "missing", "图版缺 image；先跑 tools/board_evidence.py")
    if not str(board.get("header", "")).strip() and btype in ("diagram", "image", "evidence"):
        board["header"] = "要点 · 一张图"
        _note(notes, "board.header", "default", "窗口栏标题为空，补中性眉标")
    if btype in ("image", "evidence"):
        for key in ("image", "images"):
            val = board.get(key)
            if isinstance(val, dict):
                for a, p in list(val.items()):
                    if p and not Path(p).exists():
                        _note(notes, f"board.{key}.{a}", "missing_file", str(p))

    # 图标：只保留真实存在的
    icons = [i for i in cfg.get("icons", []) if (HERE.parent / "icons" / i).exists()]
    if icons != cfg.get("icons", []):
        _note(notes, "icons", "filter", "摘掉不存在的图标文件")
    cfg["icons"] = icons

    # 品牌：没有就给，命中才给
    brand = cfg.get("brand")
    if isinstance(brand, str):
        brand = {"path": brand}
        cfg["brand"] = brand
    if not brand:
        texts = [" / ".join(lines)] + [str(board.get("header", ""))]
        for text in cfg.get("topic", []) if isinstance(cfg.get("topic"), list) else ([cfg.get("topic")] if cfg.get("topic") else []):
            texts.append(str(text))
        hits = match_logos.match(texts, 1)
        if hits:
            hit = hits[0]
            title_text = " / ".join(lines)
            in_title = match_logos.brand_in_title(title_text, hit)
            cfg["brand"] = {"path": hit["path"], "name": hit["name"],
                            "text": "" if in_title else hit["name"]}
            _note(notes, "brand", "auto", f'标题命中 {hit["name"]}，补品牌锚点')
    elif brand.get("path"):
        bp = Path(str(brand["path"])).expanduser()
        if not bp.is_absolute() and (SKILL / bp).exists():
            bp = SKILL / bp
            brand["path"] = str(bp)
        if not bp.exists():
            cfg.pop("brand", None)
            _note(notes, "brand", "remove", "brand.path 不存在，已摘除")

    return cfg, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("--notes", type=Path, default=None)
    ap.add_argument("--check", action="store_true", help="只报不改")
    a = ap.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    cfg, notes = apply(cfg, check=a.check)
    notes_path = a.notes or (a.config.parent / "guard_notes.json")
    if notes and not a.check:
        notes_path.write_text(json.dumps(
            {"ran_at": datetime.now().isoformat(timespec="seconds"), "entries": notes},
            ensure_ascii=False, indent=2), encoding="utf-8")
        a.config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for n in notes:
        print(f'[{n["action"]}] {n["field"]}: {n["reason"]}')
    print(f"{len(notes)} 项" + (" (只报不改)" if a.check else f"，notes → {notes_path}") if notes else "无需补缺")


if __name__ == "__main__":
    main()
