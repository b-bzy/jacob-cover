#!/usr/bin/env python3
"""按固定顺序轮转选风格：每出一次封面，往前挪一格，走完一圈回到起点。

独立使用有两种模式（作者 2026-12-19 定）：
  1) 默认：轮转。顺序固定，指针每次 -1 往前走（从最后一款开始往前），到头回卷。
  2) 例外：显式指定某一款（节日/品牌等特殊需求）。指定**不推进指针**，轮转照旧。

状态落在 state/style_rotation.json：
    order   当前轮转顺序（12 款）
    index   下一次要用的位置
    picks   历史（style / at / video / mode）
    last    上一次实际用的（video 相同则不重复推进，避免重渲染跳格）

用法：
  python3 tools/pick_style.py --peek                 # 下一次会用哪款（不推进）
  python3 tools/pick_style.py --next                 # 推进一格并返回
  python3 tools/pick_style.py --next --json
  python3 tools/pick_style.py --status               # 指针位置 + 最近 10 条
  python3 tools/pick_style.py --reset --start chibi  # 重置并从指定款开始往前
  python3 tools/pick_style.py --explicit guochao     # 记一次特批（不推进指针）
"""
import argparse
import hashlib
import random
import os
import tempfile
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
STATE = SKILL / "state" / "style_rotation.json"

# 轮转的固定顺序（也是风格板与 README 的呈现顺序）
ORDER = ["ghibli", "anime", "claymation", "futurism", "guochao", "gallery",
         "vangogh", "vaporwave", "porcelain", "pixel", "lowpoly", "chibi"]


def complete_packs():
    out = []
    for d in STYLES.iterdir():
        if not d.is_dir():
            continue
        if not (d / "bg-3x4.png").is_file() or not (d / "portrait.png").is_file() or not (d / "style.json").is_file():
            continue
        out.append(d.name)
    return out


def build_order(packs):
    """以固定 ORDER 为准；新增的包追加在末尾（按名字），删掉的包自动剔除。"""
    known = [p for p in ORDER if p in packs]
    extra = sorted(p for p in packs if p not in ORDER)
    return known + extra


def name_of(pack):
    sj = STYLES / pack / "style.json"
    try:
        return json.loads(sj.read_text(encoding="utf-8")).get("name", pack)
    except Exception:
        return pack


def load(packs):
    order = build_order(packs)
    if STATE.exists():
        try:
            doc = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            doc = {}
    else:
        doc = {}
    if doc.get("order") != order:
        # 顺序变了：保留上一次用过的款作为锚点，指针落在它的前一位
        last_style = (doc.get("last") or {}).get("style")
        idx = (order.index(last_style) - 1) % len(order) if last_style in order else len(order) - 1
        doc = {"order": order, "index": idx, "picks": doc.get("picks", []),
               "last": doc.get("last"), "rebuilt_at": datetime.now().isoformat(timespec="seconds")}
    if doc.get("index") is None:      # 0 是合法位置，不能用 falsy 判断
        doc["index"] = len(order) - 1   # 默认从最后一款开始，往前轮
    doc.setdefault("picks", [])
    doc.setdefault("last", None)
    return doc


def save(doc):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    doc["order"] = doc.get("order") or []
    STATE.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def peek(doc):
    order = doc["order"]
    return order[doc["index"] % len(order)]


def random_style(video, packs, state=None):
    """Pipeline only. Keep assignments separate from the manual rotation."""
    if not video or not Path(video).is_file() or not packs:
        raise ValueError("联动抽取需要原片文件和完整风格包")
    digest = hashlib.sha256()
    with Path(video).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    key = digest.hexdigest()
    state = state or STATE.with_name("pipeline_styles.json")
    state.parent.mkdir(parents=True, exist_ok=True)
    # The rendering pipeline may start several aspect ratios concurrently.
    import fcntl
    with state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
        chosen = data.setdefault("videos", {})
        if chosen.get(key) in packs:
            return chosen[key], False
        used = set(data.get("used", []))
        pool = sorted(set(packs) - used)
        if not pool:
            pool = sorted(packs)
            used.clear()
        pack = random.choice(pool)
        chosen[key] = pack
        data["used"] = sorted(used | {pack})
        with tempfile.NamedTemporaryFile("w", dir=state.parent, delete=False) as tmp:
            json.dump(data, tmp, indent=2)
        os.replace(tmp.name, state)
        return pack, True


def next_style(doc, video=None, advance=True):
    order = doc["order"]
    # 同一条视频重复渲染：不跳格，沿用上次那款
    last = doc.get("last") or {}
    if video and last.get("video") == video and last.get("style") in order:
        return last["style"], False
    style = order[doc["index"] % len(order)]
    if advance:
        doc["index"] = (doc["index"] - 1) % len(order)   # 往前（倒着走）
        doc.setdefault("picks", []).append({
            "style": style, "at": datetime.now().isoformat(timespec="seconds"),
            "video": video, "mode": "rotation"})
        doc["last"] = {"style": style, "video": video,
                       "at": datetime.now().isoformat(timespec="seconds")}
        save(doc)
    return style, True


def record_explicit(doc, pack, video=None):
    if pack not in doc["order"]:
        raise SystemExit(f"没有风格包 {pack!r}；可选：{', '.join(doc['order'])}")
    doc.setdefault("picks", []).append({
        "style": pack, "at": datetime.now().isoformat(timespec="seconds"),
        "video": video, "mode": "explicit"})
    doc["last"] = {"style": pack, "video": video,
                   "at": datetime.now().isoformat(timespec="seconds")}
    save(doc)   # 不推进 index：特批不干扰轮转
    return pack


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--peek", action="store_true")
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--start", default=None, help="reset 时指定起始款")
    ap.add_argument("--explicit", default=None, help="特批某一款，不推进指针")
    ap.add_argument("--video", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    packs = complete_packs()
    if not packs:
        raise SystemExit("没有完整的风格包（需 bg-3x4.png + portrait.png + style.json）")
    doc = load(packs)

    if a.reset:
        order = doc["order"]
        start = a.start if a.start in order else order[-1]
        doc["index"] = order.index(start)
        doc["last"] = None
        save(doc)
        print(f"已重置：下一款 = {start}（{name_of(start)}），之后往前轮")

    if a.start and not a.reset:
        order = doc["order"]
        if a.start in order:
            doc["index"] = order.index(a.start); save(doc)
            print(f"指针已移到 {a.start}")

    if a.explicit:
        p = record_explicit(doc, a.explicit, a.video)
        print(json.dumps({"explicit": p, "name": name_of(p), "note": "特批，未推进轮转"},
                         ensure_ascii=False) if a.json else
              f"特批：{p}（{name_of(p)}）——轮转指针未动")

    if a.peek:
        p = peek(doc)
        print(json.dumps({"style": p, "name": name_of(p), "index": doc["index"]},
                         ensure_ascii=False, indent=2) if a.json else
              f"下一次：{p}（{name_of(p)}）　指针 {doc['index']}/{len(doc['order'])-1}")

    if a.next:
        p, advanced = next_style(doc, video=a.video)
        nxt = peek(doc)
        print(json.dumps({"style": p, "name": name_of(p), "advanced": advanced,
                          "next_after": nxt}, ensure_ascii=False, indent=2) if a.json else
              f"本次：{p}（{name_of(p)}）" + ("　[同视频复用，未跳格]" if not advanced else "")
              + f"　下一次：{nxt}")

    if a.status:
        order = doc["order"]
        idx = doc["index"]
        print(json.dumps({"index": idx, "next": peek(doc), "order": order,
                          "picks": doc["picks"][-10:]}, ensure_ascii=False, indent=2) if a.json else
              f"指针 {idx}/{len(order)-1}　下一次：{peek(doc)}\n"
              f"顺序：" + " → ".join(order) + "\n"
              f"最近：" + ", ".join(f"{x['style']}({x['mode']})" for x in doc["picks"][-10:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
