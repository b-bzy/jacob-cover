#!/usr/bin/env python3
"""自动挑图标：按视频主题/标题，从 icons/ 与 brand-logos/ 里选 1–2 个**相关**图标。

底线（作者 2026-12-17 定）：
- 白板必须有 1–2 个图标
- 图标必须与内容相关；**宁可报错也不放无关图标**（之前 chatcut/dsh 兜底导致
  「小红书防封」的封面挂了剪辑工具图标，这是 bug，已移除）
- 平台类内容（小红书/抖音/B站/视频号）用平台自己的官方图标，缺了先联网补

用法：
  python3 tools/auto_icons.py --topic "小红书防封skill" --title "发布经常风控" --json
  → {"icons": ["xiaohongshu.png"], "why": "小红书/风控 → 平台图标"}
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
ICON_DIRS = [SKILL / "icons", SKILL / "brand-logos"]

# (关键词正则, 图标文件名, 说明)；顺序即优先级，取前 2 个。
# 平台放最前：内容提到平台时，平台图标优先于工具图标。
RULES = [
    # ---- 平台（发布/风控/涨粉类内容的第一优先级）----
    (r"小红书|红书|xhs|xiaohongshu|防封|风控|限流|薯条|笔记", "xiaohongshu.png", "小红书"),
    (r"B站|哔哩|bilibili|UP主", "bilibili.png", "B站"),
    (r"视频号|微信|公众号|wechat", "wechat.png", "微信/视频号"),
    (r"抖音|douyin|tiktok", "tiktok.png", "抖音/TikTok"),
    (r"YouTube|油管", "x.png", "海外平台"),
    # ---- AI 产品 / 模型 ----
    (r"\bChatGPT\b|\bOpenAI\b|GPT", "openai.png", "OpenAI"),
    (r"Anthropic|\bClaude\b(?! Code)", "anthropic.png", "Anthropic"),
    (r"\bClaude\s+Code\b|ClaudeCode", "claude-code.png", "Claude Code"),
    (r"\bCodex\b|Coding Agent|代码智能体", "codex-openai.png", "Codex"),
    (r"\bCursor\b", "cursor.png", "Cursor"),
    (r"\bGemini\b", "gemini.png", "Gemini"),
    (r"\bKimi\b|月之暗面", "kimi.png", "Kimi"),
    (r"\bMiniMax\b", "minimax.png", "MiniMax"),
    (r"\bNano\s*Banana\b", "nano-banana.png", "Nano Banana"),
    (r"\bQwen\b|通义千问", "qwen.png", "Qwen"),
    (r"\bDeepSeek\b|深度求索", "deepseek.png", "DeepSeek"),
    (r"\bGrok\b", "grok.png", "Grok"),
    (r"\bGitHub\b", "github.png", "GitHub"),
    (r"飞书|Lark|多维表格", "feishu.png", "飞书"),
    (r"\bVercel\b|部署", "vercel.png", "Vercel"),
    # ---- Jacob 自己的工具 ----
    (r"\bChatCut\b|剪辑|粗剪|精剪|字幕", "chatcut.png", "ChatCut 剪辑"),
    (r"\bDSH\b|DeepSeek Harness|Harness|工作台|Agent", "dsh.png", "DeepSeek Harness"),
    (r"\bOil UI\b|前端|UI 设计|组件", "oil-ui.png", "Oil UI"),
    (r"\bOil Studio\b|录屏|Studio", "oil-studio.png", "Oil Studio"),
    (r"OPC|一人公司|内容工作流|自媒体|内容流水线|选题|脚本|复盘", "chatcut.png", "内容生产"),
]

# 没匹配到时的**中性**兜底：只在内容确实是内容生产/工具类时才合理；
# 平台/评测类内容绝不拿它凑数。
NEUTRAL = [("chatcut.png", "内容生产"), ("dsh.png", "工作台")]
NEUTRAL_ONLY_WHEN = re.compile(r"内容|工作流|剪辑|自媒体|OPC|流程|skill|工具|实操")


def find(name):
    for d in ICON_DIRS:
        p = d / name
        if p.exists():
            return p
    return None


def available():
    names = set()
    for d in ICON_DIRS:
        if d.exists():
            names |= {p.name for p in d.glob("*.png") if not p.name.startswith("_")}
    return sorted(names)


def pick(texts, limit=2, allow_neutral=True):
    hits = []
    for text in [t for t in texts if str(t or "").strip()]:
        for pattern, filename, why in RULES:
            if any(h[1] == filename for h in hits):
                continue
            if re.search(pattern, str(text)) and find(filename):
                hits.append((filename, why))
            if len(hits) >= limit:
                break
        if len(hits) >= limit:
            break
    if not hits and allow_neutral:
        blob = " ".join(str(t) for t in texts)
        if NEUTRAL_ONLY_WHEN.search(blob):
            hits = [(f, w) for f, w in NEUTRAL if find(f)][:limit]
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="列出可用图标")
    a = ap.parse_args()
    if a.list:
        print(json.dumps(available(), ensure_ascii=False))
        return 0
    hits = pick(([a.title] if a.title else []) + ([a.topic] if a.topic else []) + a.text, a.limit)
    if not hits:
        msg = (f"没有匹配到相关图标。可用图标：{', '.join(available())}。"
               "请在 config 的 board.icons 里显式指定；缺图标先联网补进 brand-logos/（见 references/product-assets.md）。")
        print(json.dumps({"icons": [], "why": msg}, ensure_ascii=False) if a.json else msg)
        return 3
    out = {"icons": [h[0] for h in hits], "why": "；".join(h[1] for h in hits)}
    print(json.dumps(out, ensure_ascii=False, indent=2) if a.json
          else f"图标：{out['icons']}（{out['why']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
