#!/usr/bin/env python3
"""选风格：内容匹配 + 轮转去重 + 使用次数均衡，替代裸 random.choice。

为什么需要它：12 个风格包如果纯随机，会出现「连续三条同一个」；如果缺省写死，
又会永远第一个。这个工具把「这一条该用哪个」变成可解释的三层决策。

决策顺序：
  L0 显式指定：config.style 写了包名 → 直接用（人工优先，工具不干预）
  L1 内容匹配：把这条片子的标签（AI/工具/节日/儿童…）对到 style.json 的 best_for，
              命中就只在命中集合里挑；一个都没命中 → 放开到全部
  L2 轮转去重：排除最近 N 次用过的包（默认 3），但保底至少留 4 个候选
  L3 均衡加权：按历史使用次数反比加权（用得少的更容易中），
              支持固定 seed 复现；选中后写进 state/style_history.json

用法：
  python3 tools/pick_style.py --tags "AI,工具" --json          # 只推荐，不记录
  python3 tools/pick_style.py --tags "节日" --record           # 推荐并记账
  python3 tools/pick_style.py --simulate 24 --tags-cycle "AI,工具|节日|儿童|审美" --seed 7
  python3 tools/pick_style.py --history                        # 看历史与次数
"""
import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
HIST = SKILL / "state" / "style_history.json"

ALIASES = {
    "儿童": ["亲子", "教学", "轻松"], "科普": ["教学", "亲子"], "小孩": ["亲子", "教学"],
    "AI": ["AI", "科技", "前沿"], "人工智能": ["AI", "科技"], "工具": ["工具", "技术", "产品"],
    "节日": ["节日", "喜庆", "国潮"], "过年": ["节日", "喜庆"], "春节": ["节日", "喜庆"],
    "品牌": ["品牌", "国潮"], "怀旧": ["怀旧", "复古"], "游戏": ["游戏", "技术"],
    "文化": ["文化", "传统"], "国风": ["国潮", "文化", "传统"], "产品": ["产品", "工具"],
    "设计": ["设计", "产品"], "情绪": ["情绪", "叙事"], "故事": ["故事", "叙事"],
    "成长": ["成长", "生活"], "方法": ["方法", "方法论"], "工作流": ["方法", "工具"],
    "审美": ["审美", "生活方式"], "音乐": ["音乐", "审美"], "评测": ["评测", "工具"],
}

RECENT_SKIP = 3          # 最近 N 次不重复
MIN_CANDIDATES = 4       # 去重后至少保留几个候选（否则放宽）


def complete_packs():
    out = []
    for d in sorted(STYLES.iterdir()):
        sj = d / "style.json"
        if not sj.is_file() or not (d / "bg-3x4.png").is_file() or not (d / "portrait.png").is_file():
            continue
        try:
            doc = json.loads(sj.read_text(encoding="utf-8"))
        except Exception:
            doc = {}
        out.append({"pack": d.name, "name": doc.get("name", d.name),
                    "best_for": [str(x) for x in (doc.get("best_for") or [])],
                    "positioning": doc.get("positioning", "")})
    return out


def load_hist():
    if HIST.exists():
        try:
            return json.loads(HIST.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"picks": [], "counts": {}}


def save_hist(h):
    HIST.parent.mkdir(parents=True, exist_ok=True)
    HIST.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def score_tags(pack, tags):
    if not tags:
        return 0
    ts = set(t.lower() for t in tags)
    bf = set(str(b).lower() for b in pack["best_for"])
    hit = len(ts & bf)
    # 定位文字里出现也算弱命中
    soft = sum(1 for t in ts if t and t in pack["positioning"].lower())
    return hit * 2 + soft


def pick(tags=None, n=1, seed=None, record=False, exclude_recent=RECENT_SKIP, verbose=False, hist=None):
    packs = complete_packs()
    if not packs:
        raise SystemExit("没有完整的风格包（需 bg-3x4.png + portrait.png + style.json）")
    if hist is None:
        hist = load_hist()
    counts = hist.get("counts", {}) or {}
    raw_tags = [t for t in (tags or []) if str(t).strip()]
    tags = sorted({t for t in raw_tags} | {a for t in raw_tags for a in ALIASES.get(t, [])})

    # L1 内容匹配
    scored = [(score_tags(p, tags), p) for p in packs]
    score_of = {p["pack"]: s for s, p in scored}
    matched = [p for s, p in scored if s > 0]
    pool = matched if matched else packs
    reason = (f"内容匹配 {len(matched)} 款（标签 {','.join(tags)}）"
              if matched else ("无标签匹配，放开到全部" if tags else "未给标签，全部参与"))

    # L2 轮转去重
    recent = [x.get("style") for x in (hist.get("picks") or [])][-exclude_recent:]
    recent_set = {r for r in recent if r}
    if len(pool) > MIN_CANDIDATES:
        pool = [p for p in pool if p["pack"] not in recent_set] or pool
        reason += f"；已排除最近 {len(recent_set)} 个"

    # L3 均衡加权：count 越小权重越大
    rng = random.Random(seed)
    picks = []
    for _ in range(max(1, n)):
        if not pool:
            pool = packs
        # 使用次数越少权重越大；内容命中越多权重越大（命中 3 分 ≈ 3 倍）
        # 内容命中分平方放大（命中越多越强势），再按使用次数反比压平
        weights = [((1.0 + score_of.get(p["pack"], 0)) ** 2) /
                   (1.0 + float(counts.get(p["pack"], 0)) * 0.9) for p in pool]
        chosen = rng.choices(pool, weights=weights, k=1)[0]
        picks.append(chosen)
        counts[chosen["pack"]] = counts.get(chosen["pack"], 0) + 1
        pool = [p for p in pool if p["pack"] != chosen["pack"]]
        if not pool:
            pool = [p for p in packs if p["pack"] != chosen["pack"]] or packs

    if record:
        now = datetime.now().isoformat(timespec="seconds")
        for p in picks:
            hist.setdefault("picks", []).append({"style": p["pack"], "at": now,
                                                 "tags": tags, "source": "pick_style"})
        hist["counts"] = counts
        save_hist(hist)

    if verbose:
        print(f"[pick_style] {reason}", file=sys.stderr)
        for p in picks:
            print(f"  -> {p['pack']:11s} {p['name']}"
                  f"（已用 {counts.get(p['pack'], 0)} 次，best_for={p['best_for']}）", file=sys.stderr)
    return picks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", default="", help="逗号分隔的内容标签，如 AI,工具")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--lists", action="store_true", help="列出全部包与 best_for")
    ap.add_argument("--simulate", type=int, default=0, help="模拟连续出片，看分布")
    ap.add_argument("--tags-cycle", default="", help="模拟用：标签组用 | 分隔，循环使用")
    a = ap.parse_args()

    if a.history:
        h = load_hist()
        print(json.dumps({"counts": h.get("counts", {}), "recent": (h.get("picks") or [])[-8:]},
                         ensure_ascii=False, indent=2))
        return 0
    if a.lists:
        for p in complete_packs():
            print(f"{p['pack']:11s} {p['name']:16s} best_for={p['best_for']}")
        return 0

    tags = [t.strip() for t in a.tags.split(",") if t.strip()]

    if a.simulate:
        cycle = [g for g in a.tags_cycle.split("|") if g] or [a.tags]
        seen, rows = {}, []
        sim_hist = {"picks": [], "counts": {}}
        for i in range(a.simulate):
            tg = [t.strip() for t in cycle[i % len(cycle)].split(",") if t.strip()]
            p = pick(tags=tg, seed=(a.seed + i if a.seed is not None else None), hist=sim_hist)[0]
            seen[p["pack"]] = seen.get(p["pack"], 0) + 1
            sim_hist["picks"].append({"style": p["pack"]})
            rows.append((i + 1, p["pack"], ",".join(tg)))
        for i, pk, tg in rows:
            print(f"{i:02d}  {pk:11s} {tg}")
        print("\n按标签组看分布（这才是判断均不均衡的正确视角）：")
        by_tag = {}
        for i, pk, tg in rows:
            by_tag.setdefault(tg, {}).setdefault(pk, 0)
            by_tag[tg][pk] += 1
        for tg, d in by_tag.items():
            line = "  ".join(f"{pk}×{c}" for pk, c in sorted(d.items(), key=lambda x: -x[1]))
            flag = "  ← 只匹配到 1 款（内容决定）" if len(d) == 1 else ""
            print(f"  [{tg}] {line}{flag}")
        total = sum(seen.values())
        print(f"\n共 {total} 次；全局用到 {len(seen)}/{len(complete_packs())} 款（没用到的款=这条内容本来就不该用）")
        return 0

    picks = pick(tags=tags, n=a.n, seed=a.seed, record=a.record, verbose=not a.json)
    if a.json:
        print(json.dumps({"styles": [p["pack"] for p in picks],
                          "names": [p["name"] for p in picks],
                          "tags": tags, "recorded": a.record}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
