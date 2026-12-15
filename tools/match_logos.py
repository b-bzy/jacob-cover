#!/usr/bin/env python3
"""品牌 Logo 匹配：从标题/主题/白板眉标里认出主产品，给出本地 Logo 文件。

只做匹配，不下载、不造图标；没有对应资产时返回空，交给调用方用纯文字品牌词标。

用法：
  python3 tools/match_logos.py --text "Codex 能干什么"
  python3 tools/match_logos.py --title "MiniMax M4 / 效果如何？" --json
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
LOGO_DIR = SKILL / "brand-logos"

# (正则, 文件名, 展示名, 别名) —— 别名用于判断标题里是否已经出现品牌
LOGOS = [
    (r"\bchatgpt\b|ChatGPT|\bopenai\b|OpenAI", "openai.png", "OpenAI", ("openai", "chatgpt")),
    (r"\bcodex\b|Codex|代码智能体|Coding Agent", "codex-openai.png", "Codex", ("codex", "openai")),
    (r"\bclaude\s+code\b|Claude Code|ClaudeCode|claude-code", "claude-code.png", "Claude Code", ("claude", "claude code")),
    (r"\banthropic\b|Anthropic", "anthropic.png", "Anthropic", ("anthropic",)),
    (r"\bclaude\b|Claude", "claude.png", "Claude", ("claude",)),
    (r"\bcursor\b|Cursor", "cursor.png", "Cursor", ("cursor",)),
    (r"\bgemini\b|Gemini", "gemini.png", "Gemini", ("gemini",)),
    (r"\bnano[-\s]?banana(?:\s*(?:pro|\d+(?:\.\d+)?))?\b|Nano Banana", "nano-banana.png", "Nano Banana", ("nano banana",)),
    (r"\bgrok(?:\s*\d+(?:\.\d+)?)?\b|Grok|xAI", "grok.png", "Grok", ("grok",)),
    (r"\bdeepseek\b|DeepSeek", "deepseek.png", "DeepSeek", ("deepseek",)),
    (r"\bkimi(?:\s+k\d+)?\b|月之暗面|Moonshot(?:\s*AI)?", "kimi.png", "Kimi", ("kimi", "月之暗面", "moonshot")),
    (r"\blongcat(?:[-\s]?2(?:\.0)?)?\b|LongCat|美团龙猫", "longcat.png", "LongCat", ("longcat", "龙猫", "美团龙猫")),
    (r"\bminimax(?:\s*m\d+(?:\.\d+)?)?\b|MiniMax", "minimax.png", "MiniMax", ("minimax",)),
    (r"\bqwen\b|Qwen|通义千问|千问|通义", "qwen.png", "Qwen", ("qwen", "通义千问", "千问", "通义")),
    (r"\bqoder\b|Qoder", "qoder.png", "Qoder", ("qoder",)),
    (r"\bcopilot\b|Copilot|GitHub Copilot", "github-copilot.png", "GitHub Copilot", ("copilot",)),
    (r"\bgithub\b|GitHub", "github.png", "GitHub", ("github",)),
    (r"\bvercel\b|Vercel", "vercel.png", "Vercel", ("vercel",)),
    (r"\bz[\s-]?ai\b|GLM|智谱", "z-ai-glm.png", "Z.ai GLM", ("glm", "z ai", "zai", "智谱")),
    (r"\bzion\b|函子\s*Zion|Functorz", "zion.png", "Zion", ("zion", "函子")),
    (r"\bhypit\b|Hypit", "hypit.png", "Hypit", ("hypit",)),
    (r"\bnotchnotes\b|NotchNotes", "notchnotes.png", "NotchNotes", ("notchnotes",)),
    (r"\b(?:feishu|lark)(?:\s+cli)?\b|飞书(?:\s*CLI)?", "feishu.png", "飞书", ("feishu", "lark", "飞书")),
    (r"(?:\bx\b|X 平台|推特)|Twitter", "x.png", "X", ("x", "twitter", "推特")),
    (r"\boil[\s-]?ui(?:\s+pro)?\b|Oil UI", "oil-ui.png", "Oil UI", ("oil ui",)),
    (r"\boil[\s-]?studio\b|Oil Studio", "oil-studio.png", "Oil Studio", ("oil studio",)),
    (r"\bego[\s-]?lite\b|Ego Lite", "ego-lite.png", "Ego Lite", ("ego lite",)),
    (r"\bselector\b|Selector", "selector.png", "Selector", ("selector",)),
]
# 记录顺序：长名优先，避免 "Claude Code" 被 "Claude" 抢先
ORDER = {"claude-code.png": 0, "codex-openai.png": 1, "github-copilot.png": 2, "nano-banana.png": 3,
         "z-ai-glm.png": 4, "github.png": 5, "x.png": 9}


def _norm(value):
    return re.sub(r"\s+", "", str(value or "")).lower()


def match(texts, limit=2):
    """在若干段文字里找主产品；只取最靠前的一段命中，返回 [dict(...)]。"""
    found = []
    for text in [t for t in texts if str(t or "").strip()]:
        seen = set()
        hits = []
        for pattern, filename, name, aliases in LOGOS:
            if filename in seen:
                continue
            if re.search(pattern, text, flags=re.I):
                path = LOGO_DIR / filename
                if not path.exists():
                    continue
                seen.add(filename)
                hits.append({"file": filename, "path": str(path), "name": name, "aliases": list(aliases)})
        if hits:
            hits.sort(key=lambda h: ORDER.get(h["file"], 5))
            found = hits[:limit]
            break
    return found


def brand_in_title(title, hit):
    low = _norm(title)
    return any(_norm(a) in low for a in hit.get("aliases", []) if a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="append", default=[], help="标题/主题/眉标，可多次传入")
    ap.add_argument("--title", default="")
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    texts = ([a.title] if a.title.strip() else []) + a.text
    hits = match(texts, a.limit)
    for h in hits:
        h["in_title"] = brand_in_title(a.title, h)
    if a.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        if not hits:
            print("未命中品牌资产：用纯文字品牌词标，不要编图标。")
        for h in hits:
            print(f'{h["name"]}\t{h["path"]}\t标题已含品牌={h["in_title"]}')
    return 0 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
