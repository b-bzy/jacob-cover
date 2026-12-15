#!/usr/bin/env python3
"""标题候选：按 A/B 类规则一次草拟 3 个两行候选，供作者定稿。

标题第一原则是直白：一眼说清「是什么 + 怎么样」或「干什么 + 什么结果」。
代理只草拟，**作者定稿后才锁**，锁了只断行、不改写。

用法：
  python3 tools/title_draft.py --text 01_稿件/口播稿.md
  python3 tools/title_draft.py --topic "Codex 能干什么" --model deepseek-v4.1-flash
"""
import argparse, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sn_api

SYSTEM = """你是一位中文视频封面标题编辑。封面标题必须直白：一眼说清「是什么 + 怎么样」或「干什么 + 什么结果」。
禁止：绕弯、卖关子、悬念、隐喻、抽象概念、反转短语（“不只 X”）、缺参照物的悬空数字（“成本仅1/5”“提速3倍”）、
空洞模板副行（“真实项目实测”“硬核深度实测”“创意新玩法”）。缩略图 1 秒看不懂就重写。
A 类（新模型/新工具评测）：第一行放简短模型/产品名（≤14 字符），第二行 4–6 个汉字直给发问或判断。
B 类（痛点/方法/复盘）：两行各 4–5 个汉字，直说问题或结果。
只输出 JSON，不要解释。"""

SCHEMA = """{
  "candidates": [
    {"type": "A|B", "lines": ["第一行", "第二行"], "why": "一句话理由"},
    {"type": "A|B", "lines": ["第一行", "第二行"], "why": "一句话理由"},
    {"type": "A|B", "lines": ["第一行", "第二行"], "why": "一句话理由"}
  ]
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", type=Path, help="字幕/口播稿/转录文件（txt/srt/ass/md）")
    ap.add_argument("--topic", default="", help="没有文稿时给主题")
    ap.add_argument("--model", default=sn_api.CHAT_MODEL)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    source = a.topic.strip()
    if a.text:
        raw = a.text.read_text(encoding="utf-8", errors="ignore")
        lines = [ln for ln in raw.splitlines() if ln.strip() and not ln.strip().isdigit()
                 and "-->" not in ln and not ln.startswith(("WEBVTT", "NOTE"))]
        source = "\n".join(lines)[:12000]
    if not source:
        sys.exit("需要 --text 或 --topic")

    prompt = f"""视频内容（字幕/文稿）：
{source}

请按规则草拟 3 个封面主标题候选，覆盖不同角度（结论、对比、方法），全部两行、逐行断好。
输出 JSON：{SCHEMA}"""
    text = ""
    for _ in range(2):
        text = sn_api.chat_text(prompt, SYSTEM, model=a.model, temperature=0.6, max_tokens=4000)
        if text and text.strip():
            break
    if not text.strip():
        sys.exit("标题候选：模型返回空，稍后重试")
    data = sn_api.extract_json(text)
    cands = data.get("candidates", [])[:3]
    for c in cands:
        c["joined"] = "".join(c.get("lines", []))
    if a.json:
        print(json.dumps({"model": a.model, "candidates": cands}, ensure_ascii=False, indent=2))
    else:
        for i, c in enumerate(cands, 1):
            print(f'{i}. [{c.get("type","?")}] {c["lines"][0]} / {c["lines"][1]}  —— {c.get("why","")}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
