#!/usr/bin/env python3
"""自动挑图标：按视频主题/标题，从 icons/ 与 brand-logos/ 里选 1-2 个相关图标。

底线：editorial 版式要求白板里至少 1 个图标；没有合适图标就报错，不许留空。

用法：
  python3 tools/auto_icons.py --topic "OPC 内容工作流" --title "B端产品第一步" --json
  → {"icons": ["chatcut.png", "dsh.png"], "why": "命中 OPC/内容工作流 → 剪辑与工作台工具"}
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
ICON_DIRS = [SKILL / "icons", SKILL / "brand-logos"]

# (关键词正则, 图标文件名, 说明)；按顺序匹配，取前 2 个
RULES = [
    (r"OPC|一人公司|内容工作流|自媒体|内容流水线", "chatcut.png", "内容剪辑工具"),
    (r"OPC|一人公司|工作台|工作流|流程", "dsh.png", "工作台/Agent"),
    (r"\bChatCut\b|剪辑|粗剪|精剪", "chatcut.png", "ChatCut 剪辑"),
    (r"\bDSH\b|DeepSeek Harness|Harness|\bDSH\b", "dsh.png", "DeepSeek Harness"),
    (r"\bOil UI\b|前端|UI 设计|组件|设计规范", "oil-ui.png", "Oil UI 设计系统"),
    (r"\bOil Studio\b|录屏|Studio", "oil-studio.png", "Oil Studio 录屏"),
    (r"\bDeepSeek\b|深度求索", "deepseek.png", "DeepSeek"),
    (r"飞书|Lark|多维表格", "feishu.png", "飞书"),
    (r"\bCodex\b|Coding Agent|代码智能体", "codex-openai.png", "Codex"),
    (r"\bClaude\s+Code\b|ClaudeCode", "claude-code.png", "Claude Code"),
    (r"\bClaude\b", "claude.png", "Claude"),
    (r"\bCursor\b", "cursor.png", "Cursor"),
    (r"\bKimi\b|月之暗面", "kimi.png", "Kimi"),
    (r"\bMiniMax\b", "minimax.png", "MiniMax"),
    (r"\bNano\s*Banana\b|香蕉", "nano-banana.png", "Nano Banana"),
    (r"\bGemini\b", "gemini.png", "Gemini"),
    (r"\bQwen\b|通义千问", "qwen.png", "Qwen"),
    (r"\bVercel\b|部署", "vercel.png", "Vercel"),
    (r"\bGitHub\b", "github.png", "GitHub"),
    (r"选题|脚本|拍摄|复盘|内容|短视频", "chatcut.png", "内容生产"),
]


def find(name):
    for d in ICON_DIRS:
        p = d / name
        if p.exists():
            return p
    return None


def pick(texts, limit=2):
    hits = []
    for text in [t for t in texts if str(t or "").strip()]:
        for pattern, filename, why in RULES:
            if any(h[1] == filename for h in hits):
                continue
            if re.search(pattern, text, flags=re.I) and find(filename):
                hits.append((filename, why))
            if len(hits) >= limit:
                break
        if len(hits) >= limit:
            break
    if not hits:
        for filename, why in (("chatcut.png", "内容生产"), ("dsh.png", "工作台")):
            if find(filename) and len(hits) < limit:
                hits.append((filename, why))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    hits = pick(([a.title] if a.title else []) + ([a.topic] if a.topic else []) + a.text, a.limit)
    if not hits:
        # 兜底：内容类视频默认给内容生产两个图标
        fallback = [("chatcut.png", "内容生产"), ("dsh.png", "工作台")]
        hits = [(f, w) for f, w in fallback if find(f)][:a.limit]
    out = {"icons": [h[0] for h in hits], "why": "；".join(h[1] for h in hits)}
    print(json.dumps(out, ensure_ascii=False, indent=2) if a.json
          else f"图标：{out['icons']}（{out['why']}）")
    return 0 if hits else 3


if __name__ == "__main__":
    sys.exit(main())
