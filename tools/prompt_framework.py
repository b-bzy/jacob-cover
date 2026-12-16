#!/usr/bin/env python3
"""提示词骨架：抽帧选块 / 场景背景 / 内容配图，三套共用一个结构。

原则（与 oil-cover 的骨架同源，但适配"代码拼版"这条路线）：
  1. 数字代替形容词：留白、占比、角度、字号都写成百分比或区间。
  2. 正反双写：每条"必须 X"后面跟"且 ZERO/NO Y"。
  3. 单一焦点：一张图只允许一个视觉重心、一个可读主体。
  4. 参考图编号：Image 1/2 各是什么角色，写死；没有就明说"不要编"。
  5. 可验证：生成/选块完能逐条核对（无字、无 UI、留白够不够、裁框包没包住）。

本文件只产出 prompt 文本，不发请求；调用方自己拿 key 发。
"""
from __future__ import annotations

# 三画幅的预留区（数字都相对画布；白板/标题/人像的位置来自 layout.py 的硬规则）
RESERVED = {
    "4x3": ("exact 4:3 horizontal (1280x960).",
            "the top 40% and the whole LEFT half stay almost empty and pale — a two-line title and a "
            "cream window panel sit there; keep the subject out of x<0.52 and y<0.40.",
            "a solid standing edge (grass/rock/street/roof line) at the BOTTOM-RIGHT within "
            "x 0.55-1.0, y 0.62-1.0, so the composited portrait has ground under it."),
    "3x4": ("exact 3:4 vertical (960x1280).",
            "the top 35% stays nearly empty and pale — the title goes there; keep the subject out of y<0.35.",
            "a solid standing edge at the BOTTOM-RIGHT within x 0.45-1.0, y 0.60-1.0 for the portrait."),
    "16x9": ("exact 16:9 wide (2048x1152).",
             "the LEFT half stays nearly empty and pale — the title column goes there; keep the subject "
             "out of x<0.50.",
             "a solid standing edge at the BOTTOM-RIGHT within x 0.55-1.0, y 0.60-1.0 for the portrait."),
}

# 背景禁令：每条都显式否定，避免模型"平均化"后偷偷加回去
BG_FORBIDDEN = (
    "ZERO text, letters, numbers, watermark, signature, logo, seal; "
    "ZERO UI, window, panel, card, frame, border, browser chrome; "
    "ZERO people, faces, hands, silhouettes, animals as subjects; "
    "ZERO dark mass behind the title zone; ZERO oversaturated sky; "
    "ZERO plastic gradient orbs, neon glow, heavy vignette; "
    "ZERO photorealism, ZERO 3D render, ZERO photograph"
)

CONTENT_FORBIDDEN = (
    "ZERO text, letters, numbers, labels, captions, logos, watermark; "
    "ZERO fake UI or fake charts; ZERO people, faces, hands; "
    "ZERO borders, frames, device mockups; ZERO stock-photo look"
)


def scene_prompt(style_doc: dict, scene_text: str, aspect: str, extra_neg: str = "") -> str:
    """场景背景：六段式，场景段之外全部来自风格包。"""
    p = (style_doc or {}).get("prompt", {}) or {}
    canvas, reserved, ground = RESERVED[aspect]
    head = ", ".join(x for x in (p.get("lineage"), p.get("light_color"), p.get("material")) if x)
    parts = [
        "Use case: background plate for a video cover. One single clean plate, no typography.",
        f"Canvas: {canvas}",
        f"Reserved zones: {reserved}",
        f"Standing ground: {ground}",
        f"Scene: {scene_text}.",
        f"Light & palette: {p.get('light_color', 'warm late-afternoon light')}.",
        f"Texture & linework: hand-painted watercolor concept art, visible paper grain, thin warm ink "
        f"linework, low contrast, airy; {p.get('material', 'soft watercolor wash')}.",
        f"FORBIDDEN: {BG_FORBIDDEN}" + (f"; {extra_neg}" if extra_neg else "") + ".",
        "Avoid: any readable text, any interface element, any person, any hard black outline, "
        "any dark block under the title area, any oversaturated sky, any decorative floating object.",
    ]
    return "\n".join(parts)


def evidence_prompt(labels: str) -> str:
    """抽帧选块：只选一块、给归一化裁框，输出 JSON。"""
    return f"""Task: pick ONE block of real screen evidence from these candidate frames of the same video,
for a cover whiteboard where it will be shown at about 60% of a card's width. At that size the block
must still read at a glance: a result panel, one big verdict card, 2-3 large artifact cards, or a
before/after comparison — not a whole workspace.

Candidates (in time order):
{labels}

Pick:
- ONE self-contained card / floating dialog / result panel with its own complete border — the kind of
  block that still reads when shown small. If the frame shows a floating card/dialog in front of a
  slide or workspace, crop ONLY that card: exclude the slide behind it, its arrow, side lists and
  every surrounding background text.
- a block with its own complete border/background: one panel, one result card, a 2-3 card gallery, a
  comparison view, or one large chart with a readable headline.
- prefer the frame where the block is LARGEST and sharpest; ties go to the more on-topic one.
- the block must already be FULLY inside the frame with visible margins on all four sides; never pick a block whose glyphs run to the frame edge (they are cut off in the source).
- prefer fewer, larger glyphs over rich small text: a clean 3-row card beats a dense slide/wall of text.

Reject:
- multi-column small-text tables, dense text slides, whole multi-pane workspaces, toolbars, timelines, sidebars;
- people / webcam bubbles / subtitles / watermarks / loading or blank pages;
- blocks cropped at the source frame's own edges (left/right/top/bottom) — glyphs touching the frame border are already cut;
- decorative large type scattered on a canvas, lyric-style text (it is not "a block").

Crop:
- normalized 0-1 box, x/y = top-left, w/h = size; shortest side >= 0.40 of the frame;
- leave 6% margin around the block on all sides; the box must fully contain the block's four edges;
- follow the block's natural border, never cut a glyph in half; do not force a fixed aspect ratio;
- crop tight to the chosen card: do not include background slide text or the workspace around it.
- Selection is decoupled from cleanup: never switch frames because a URL bar or a price tag appears;
  the cleanup happens later.

Also give:
- header: <=10 characters of real on-screen text (do not invent); empty if none is readable.
- one_glance: <=16 characters describing what a viewer understands in 0.5s (not on the cover).
- reason: one sentence on why this block proves the topic.

Self-check before answering: shrunk to a card, is the block still readable? Is its four sides fully
inside the box? Is any glyph cut?

Return JSON only:
{{"frame": "F3", "crop": {{"x": 0.08, "y": 0.22, "w": 0.84, "h": 0.56}}, "header": "实测 · 三栏",
  "one_glance": "三种方案对比", "reason": "一句话"}}"""


def content_prompt(subject: str, aspect: str, style_doc: dict | None = None) -> str:
    """内容配图：白板里要一张插画（不是文字）时用；画面里绝不带字。"""
    p = (style_doc or {}).get("prompt", {}) or {}
    canvas = {"4x3": "exact 4:3 horizontal", "3x4": "exact 3:4 vertical",
              "16x9": "exact 16:9 wide"}[aspect]
    return "\n".join([
        "Use case: one content illustration plate for a cover whiteboard. No typography at all.",
        f"Canvas: {canvas}, single flat plate.",
        f"Subject: {subject}. Exactly one subject; no supporting cast, no collage.",
        "Composition: the subject sits in the RIGHT half or lower third, with at least 45% of the "
        "canvas kept quiet and pale on the opposite side; one visual focus only, no scattered props.",
        f"Style: {'hand-painted watercolor concept art, low contrast, airy, thin warm ink linework' if not p else p.get('lineage', 'hand-painted watercolor concept art')}.",
        f"FORBIDDEN: {CONTENT_FORBIDDEN}.",
        "Avoid: text of any kind, UI chrome, fake data charts, human figures, borders, stock-photo look.",
    ])

# 白板内容卡比例（与 layout 的 board 尺寸一致）
BOARD_SIZES = {"4x3": "1728x640", "3x4": "1280x640", "16x9": "2048x640"}


def evidence_rebuild_prompt(aspect: str, header: str = "", headline: str = "") -> str:
    """把选中的真实内容块重绘成一张干净的「编辑级内容卡」（白板里那块），由 U1 生图。

    版式借 oil-cover 的排版秩序：小眉标 + 细分割线 + 超大粗体标题 + 大字要点，
    但内容必须逐字来自裁块；图里不带外框和窗口栏（窗口栏由 layout.py 叠加）。"""
    sizes = {"4x3": "2.7:1 wide", "3x4": "2:1 wide", "16x9": "3.2:1 wide"}[aspect]
    eyebrow = f' Eyebrow line: "{header}", set small (about 0.30x the headline size), letter-spaced.' if header else ""
    hero = (f' Hero headline: "{headline}" — render it VERBATIM, as the single largest text on the card, '
            f'heavy editorial serif or heavy modern sans, roughly 22%-30% of the card height.') if headline else \
           ' Hero headline: use the source\'s own primary heading (the largest heading in Image 1) VERBATIM, ' \
           'as the single largest text on the card, roughly 22%-30% of the card height.'
    return "\n".join([
        "Use case: rebuild one real reference frame into an editorial content card for a video-cover whiteboard.",
        "Input: Image 1 is a real screen crop selected from a video. It is the only source of truth for content.",
        "Task: redraw ONLY the meaningful content of Image 1 as a magazine-style editorial card — same information, "
        "far stronger hierarchy, larger type. Do not add new facts, numbers, labels, or sections.",
        f"Canvas: exact {sizes} horizontal card, flat, no margins, no outer border, no device frame, no scene "
        "background (code adds the window bar and rounded frame later).",
        "HARD HIERARCHY — this is the whole point of the card:",
        " 1) an eyebrow line at the very top, small and quiet, with a THIN hairline rule directly under it "
        "spanning most of the card width;"
        f" 2) then ONE hero headline, by far the biggest element on the card;{eyebrow}"
        f"{hero}"
        " 3) then the supporting content as large, crisp, generously spaced rows (2-5 rows), each row's type "
        "about 0.55x the headline size — big enough to read at thumbnail size, never tiny body text.",
        "Typography: heavy high-contrast Chinese (Source Han Serif Heavy / a bold Song or a heavy modern sans), "
        "deep charcoal #111827 on warm off-white #FFFCF6, tight leading on the headline, airy leading on rows. "
        "No text smaller than 4.5% of the card height. Left-align everything on one grid.",
        "Keep EVERY numbered item from the source (e.g. 1-5); never drop, merge or renumber. "
        "Keep the original wording verbatim — do not correct, translate or paraphrase.",
        "Colour: warm off-white base, charcoal text, at most one muted accent (soft celadon or warm sand) used only "
        "on small square step numbers; thin light dividers; flat, no gradients, no cards inside cards.",
        "Cleanup: remove browser bars, tabs, URLs, domain text, price tags, currency figures, avatars, webcam bubbles, "
        "subtitles, watermarks, sidebars, toolbars, timestamps, and all tiny unreadable noise.",
        "FORBIDDEN: ZERO people, faces, avatars, webcam; ZERO URLs or domain text; ZERO prices or currency; "
        "ZERO watermark/logo; ZERO photo realism, 3D, neon, gradients or glassy panels; ZERO garbled or half-cut "
        "Chinese characters; ZERO fake checklists, emoji or invented icons; ZERO outer border, browser chrome or "
        "nested window frames; ZERO dense tiny text walls.",
        "Avoid: dark background, tilted card, drop shadow, extra panels, decorative blobs, three or more text sizes "
        "competing with the headline.",
        "Return exactly one flat editorial content-card image.",
    ]) + "\n"


def tighten_prompt(header: str = "") -> str:
    """第二轮：在已选中的裁块里，再把单个主卡片抠紧（去掉周围背景文字/箭头/侧栏）。"""
    hint = f' The main card may carry the label "{header}".' if header else ""
    return ("This image is a crop from a video screenshot." + hint + " Find the single self-contained "
            "card / panel / dialog that is the main subject. Return ONLY its tight bounding box normalized "
            "to THIS image (0-1, origin top-left): {\"x\":..,\"y\":..,\"w\":..,\"h\":..}. "
            "The box must include the whole card (its border, title and every row) and exclude background "
            "slide text, arrows, sidebars, webcam bubbles, subtitles and other blocks. "
            "If there is no single clean card, return the whole image (0,0,1,1). Return JSON only.")
