#!/usr/bin/env python3
"""新增风格包：按宫崎骏那套的结构 1:1 建一套新的（bg×3 + portrait + font + style.json + sample）。

用法：
  python3 tools/build_new_style.py --name vangogh
  python3 tools/build_new_style.py --name gallery --portrait-only

产出目录结构与 styles/ghibli 完全一致：
  styles/<name>/bg-4x3.png  bg-3x4.png  bg-16x9.png
  styles/<name>/portrait.png（透明）
  styles/<name>/font.ttf
  styles/<name>/style.json
  styles/<name>/sample.png（用 ghibli 那套内容渲染一张）
"""
import argparse, base64, io, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
API = "https://token.sensetime.com/api/v1"
MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")
SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}
PHOTO_CANDIDATES = [
    "/Users/jacob/Desktop/Jacob-自媒体/已发布|OPC工作台-2026-12-13/05_过程素材/02_人像与抠图/原始照片.jpg",
]

BG_RULE = ("BACKGROUND RULE — non-negotiable: the background is a SOLID, UNIFORM, PURE WHITE #FFFFFF field with "
           "zero texture: no paper grain, no colour wash, no gradient, no vignette, no drop shadow, no glow, no "
           "splashes, no splatter, no brush marks, no mist, no frame. The silhouette meets that white on a CRISP, "
           "HARD, CLEAN edge with no soft bleed or halo; every line and colour lives strictly INSIDE the body. "
           "Plain pure white background, no scenery, no text.")


PACKS = {
    "vangogh": {
        "name": "梵高 · 厚涂油画",
        "positioning": "厚涂笔触、漩涡状纹理、浓烈饱和（明黄/钴蓝/赭红），自然景物主题",
        "best_for": ["情绪", "故事", "观念", "叙事"],
        "prompt": {
            "lineage": "Van Gogh style oil painting, thick impasto brushstrokes, swirling turbulent sky",
            "light_color": "strong golden light, glowing halo around the sun and moon, deep cobalt #1F4E9C, "
                           "viridian #2E6B5A, ochre #C98B2E, warm wheat #D9B44A, night crimson #8C3B2E",
            "material": "visible impasto ridges, swirling directional strokes, bold contour lines, "
                        "high saturation, painterly movement",
            "composition": "upper-left kept calm and open for the two-line title; lower third a rolling "
                           "sunlit field with cypress trees on the RIGHT edge as a standing ground; "
                           "one swirling sky mass upper right",
            "negatives": "no people, no text, no watermark, no photo realism, no flat vector shapes, "
                         "no dark muddy foreground behind the title zone",
        },
        "portrait_prompt": "Repaint this photo as a Van Gogh style oil portrait of the same person: short black "
                           "hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right "
                           "hand in a peace sign, upper body facing the camera, thick impasto brushstrokes, "
                           "swirling directional strokes, bold dark outlines, saturated cobalt/viridian/ochre "
                           "palette. " + BG_RULE,
    },
    "gallery": {
        "name": "明亮画廊 · 杂志浅底",
        "positioning": "对齐 oil-cover 的封面底色：暖瓷白纸感 + 极细微网格 + 低饱和亮色水彩雾气；通透明亮不灰暗",
        "best_for": ["评测", "工具", "方法", "产品"],
        "prompt": {
            "lineage": "bright airy fine-art gallery editorial background, light paper surface with soft abstract watercolor mist",
            "light_color": "soft diffused daylight; base warm porcelain white #FAF8F5 with cream #F6F1E7, "
                           "one pale mist-celadon #DAE8E2 wash and one pale warm sand #F4E4CE wash, all airy and bright",
            "material": "subtle tactile gallery paper grain, an ultra-fine architectural micro-grid barely visible, "
                        "delicate soft-edged watercolor mist washes with no hard borders",
            "composition": "upper-left half stays almost plain pale for a two-line black title; "
                           "a gentle pale warm-sand wash blooms along the bottom and the RIGHT edge as a soft standing "
                           "ground for a composited figure; mist washes cover 30-45% of the canvas, edges only",
            "negatives": "no dark tones, no gray murk, no heavy shadows, no people, no text, no watermark, "
                         "no photographic realism, no saturated neon, no dark mass behind the title zone",
        },
        "portrait_prompt": "Repaint this photo as a bright clean watercolor illustration portrait of the same person: "
                           "short black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, "
                           "right hand in a peace sign, upper body facing the camera. Light airy pastel palette on a "
                           "warm cream ground, soft watercolor edges, visible paper grain, thin ink contour only where "
                           "it helps, BRIGHT and fresh — no dark gray tones, no photographic skin texture, no heavy "
                           "shadows. " + BG_RULE,
    },
}



NEW_PACKS = {
    "futurism": dict(
        name="未来主义 · 科技发光",
        positioning="流线型结构、冷蓝金属与发光界面，暗底冷光，适合 AI/工具/前沿主题",
        best_for=["AI", "工具", "前沿", "科技"],
        theme=dict(ink="#F2F6FF", ink2="#AFC0D8", cream="#0F1726", accent="#4FD1E0",
                   board_fill="#101A2E", board_line="#2C4560", board_head="#16233A",
                   board_text="#DCE8F7", board_num="#6FB6C9", board_sub="#9FB4CB",
                   board_rowline="#27405C", board_dots=["#4FD1E0", "#4FD1E0", "#4FD1E0"], veil=None),
        prompt=dict(
            lineage="futuristic tech-key-art background, sleek streamlined architecture, luminous interface panels, cold light trails",
            light_color="deep midnight navy #0B1424 to #16233A, luminous cyan #4FD1E0 rim light, cold silver #C7D6E6, "
                        "a single warm accent #E0A24F for contrast, high-speed light streaks",
            material="smooth brushed metal and glass, thin glowing line work, soft volumetric haze, mirrored reflections, "
                     "crisp geometric silhouettes, faint holographic grid",
            composition="top 32% almost plain deep navy for a two-line light title; the interest is a luminous city/engine "
                        "mass in the RIGHT third with sweeping light trails; a solid metallic ground edge at the bottom right "
                        "for the composited figure",
            negatives="no people, no text, no logo, no watermark, no photoreal city photo, no neon rainbow, no clutter, "
                      "no bright mass behind the title zone"),
        portrait=("Repaint this photo as a futuristic tech-illustration portrait of the SAME person: young Chinese man, "
                  "short black hair, thin black-framed glasses, light-blue denim shirt with a dark canvas strap, right hand "
                  "making a peace sign. Style: sleek semi-realistic digital illustration, cool cyan rim light on the hair and "
                  "shoulders, brushed metal and glass highlights, faint holographic sheen on the fabric, controlled colour "
                  "palette of midnight navy / cold silver / one warm accent, crisp clean edges, no heavy texture. " + BG_RULE),
    ),
    "anime": dict(
        name="日系动画 · 都市黄昏",
        positioning="现代都市夜景与校园黄昏：清晰线条、暮色天空、暖窗灯光、电车与楼群，青春叙事感",
        best_for=["成长", "叙事", "生活", "情绪"],
        prompt=dict(
            lineage="modern Japanese anime background art, crisp line work, urban dusk and campus twilight, Makoto-Shinkai-like clarity",
            light_color="dusk gradient: pale peach #FFD9B0 into lavender #B49BD8 into deep cyan #2E5C8A, "
                        "warm window glow #FFC46B, cool street #3E5A78, clean white highlights",
            material="crisp thin line art, flat anime colour with two-tone cel shading, detailed specular highlights, "
                     "clean dusk gradient sky, warm window lights, subtle lens flare only at the edge",
            composition="top 32% is a PALE dusk sky (peach into lavender — kept light so a dark title stays readable); "
                        "interest sits in the lower third and the RIGHT edge — campus railings, a riverside road, "
                        "city towers with warm lit windows and a passing tram — with a solid standing edge at the bottom right",
            negatives="no people, no text, no watermark, no photo realism, no heavy grain, no dark murk, "
                      "no busy detail behind the title zone"),
        portrait=("Repaint this photo as a modern Japanese anime character illustration of the SAME person: young Chinese man, "
                  "short black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a "
                  "peace sign. Style: crisp thin line art, bright saturated anime colour, two-tone cel shading, detailed hair "
                  "highlights, luminous eyes behind the glasses, clean fresh look, natural anime proportions, face recognisably "
                  "the same person. " + BG_RULE),
    ),
    "claymation": dict(
        name="黏土定格 · plasticine",
        positioning="黏土定格动画：橡皮泥质感、圆润手工造型、可见指纹与捏痕、柔棚光，温暖手作感",
        best_for=["手作", "故事", "亲子", "趣味"],
        theme=dict(ink="#3A2A1E", ink2="#7A604C", cream="#FFF6E9", accent="#E0704B",
                   board_fill="#FFFBF2", board_line="#E4D2B8", board_head="#FBEFDC",
                   board_text="#4A3526", board_num="#D9714E", board_sub="#7C6250",
                   board_rowline="#E8D8C0", board_dots=["#E0704B", "#E8B04B", "#E0704B"], veil=None),
        prompt=dict(
            lineage="claymation stop-motion set, plasticine modelling clay, handmade rounded props, visible fingerprints and tool marks",
            light_color="soft studio daylight, warm butter #F6E4C4 background, terracotta #C9704E, "
                        "sage #8FA97C, butter yellow #E8C25A, soft grey-beige shadows",
            material="matte modelling clay with subtle fingerprints, slightly imperfect hand-shaped edges, "
                     "tiny tool grooves, soft studio shadow, miniature set scale, no gloss",
            composition="top 32% is a plain warm clay backdrop for a two-line dark brown title; tiny handmade clay "
                        "props (trees, hills, a little house, clouds) fill the lower third and the RIGHT edge, "
                        "with a soft clay ground edge at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photo realism, no glossy plastic, no neon, "
                      "no busy detail behind the title zone"),
        portrait=("Repaint this photo as a claymation plasticine figure of the SAME person: young Chinese man, short black hair, "
                  "thin black-framed glasses, denim shirt, dark strap, right hand making a peace sign. Style: hand-modelled "
                  "plasticine — matte clay surface, soft rounded simplified forms, visible fingerprints and tiny tool marks, "
                  "slightly imperfect handmade edges, soft studio light, miniature puppet proportions but recognisable face "
                  "through the clay glasses and hair. " + BG_RULE),
    ),
    "guochao": dict(
        name="红金国潮 · 喜庆华丽",
        positioning="中国红 + 鎏金 + 传统纹样 + 现代排版，喜庆华丽，适合节日/品牌/国潮主题",
        best_for=["节日", "品牌", "国潮", "喜庆"],
        theme=dict(ink="#2A1414", ink2="#7A4A3A", cream="#FBF1E2", accent="#C8362B",
                   board_fill="#FFF8EC", board_line="#E2C6A6", board_head="#F7E7D2",
                   board_text="#4A2A1E", board_num="#B5533C", board_sub="#8A5A44",
                   board_rowline="#E8D2B6", board_dots=["#C8362B", "#C8362B", "#C8362B"], veil=None),
        prompt=dict(
            lineage="Chinese New-Year guochao poster art, red and gold, traditional auspicious patterns, modern flat layout",
            light_color="festive China red #C8362B and #A8231C, gilded gold #D9A441, warm cream paper #FBF1E2, "
                        "ink black #2A1414 accents, soft lantern glow",
            material="flat vector-like guochao shapes, gold foil texture on ornaments, clean cream paper ground, "
                     "cloud-and-wave pattern, lantern and plum-blossom motifs, crisp edges",
            composition="top 32% clean cream paper with a thin gold border for a two-line ink-black title; red-gold ornaments "
                        "(lanterns, clouds, waves, plum blossoms) hang along the RIGHT edge and the bottom, with a solid ground "
                        "edge at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photo realism, no neon, no western style, "
                      "no busy pattern behind the title zone"),
        portrait=("Repaint this photo as a guochao (Chinese trendy) flat-illustration portrait of the SAME person: young Chinese "
                  "man, short black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making "
                  "a peace sign. Style: clean vector-like guochao line art, flat colour blocks, China-red and gilded-gold accent "
                  "lighting on the edges, cream paper backdrop inside the body, gold foil detail on the strap, crisp outlines, "
                  "festive but restrained, face recognisably the same person. " + BG_RULE),
    ),
    "vaporwave": dict(
        name="蒸汽波 · 复古霓虹",
        positioning="粉紫渐变落日、霓虹网格地面、棕榈与古典雕塑、复古电脑窗口，怀旧迷幻的电子美学",
        best_for=["怀旧", "审美", "音乐", "生活方式"],
        theme=dict(ink="#FFF0FB", ink2="#D9B8E8", cream="#1A1230", accent="#FF6FD8",
                   board_fill="#221436", board_line="#5B3F7A", board_head="#2A1A44",
                   board_text="#F6E4FF", board_num="#FF8FD9", board_sub="#C9A8DE",
                   board_rowline="#4B3568", board_dots=["#FF6FD8", "#6FE0F0", "#A46BFF"], veil=None),
        prompt=dict(
            lineage="vaporwave aesthetic background art, retro 1990s digital nostalgia, neon sunset grid, marble statue and palm silhouettes",
            light_color="sunset gradient magenta #FF6FD8 into violet #A46BFF into deep indigo #3B2E7A, "
                        "cyan glow #6FE0F0, warm peach horizon #FFB27A, dark plum shadows",
            material="neon wire-grid floor, chrome and glass reflections, subtle CRT scanlines, "
                     "dithered gradient sky, VHS softness at the edges, glossy plastic",
            composition="the top 32% is a calm gradient sky for a two-line light title; the interest is a neon sun disc "
                        "and a wire-grid ground in the lower third with palm silhouettes and a classical marble bust fragment "
                        "on the RIGHT edge; a solid glowing ground line at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photo realism, no busy detail behind the title zone, "
                      "no rainbow clutter"),
        portrait=("Repaint this photo as a vaporwave retro-digital illustration of the SAME person: young Chinese man, short "
                  "black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a peace "
                  "sign. Style: vaporwave colour grade — magenta and cyan neon rim light on the hair and shoulders, violet "
                  "shadows, glossy chrome highlights, subtle CRT scanline texture over the figure, 1980s airbrush feel, "
                  "clean crisp silhouette, face recognisably the same person. " + BG_RULE),
    ),

    "porcelain": dict(
        name="青花瓷绘 · 钴蓝白瓷",
        positioning="钴蓝线描、白瓷底色、蓝白单色、釉下绘制、花鸟纹样与连续边饰，留白构图，瓷釉光泽",
        best_for=["文化", "品质", "传统", "雅致"],
        theme=dict(ink="#15325C", ink2="#4A6690", cream="#F8FBFE", accent="#1E4E8C",
                   board_fill="#FBFDFF", board_line="#C9D8E8", board_head="#EFF5FB",
                   board_text="#27456F", board_num="#3C6FA8", board_sub="#5A7699",
                   board_rowline="#D5E2F0", board_dots=["#1E4E8C", "#1E4E8C", "#1E4E8C"], veil=None),
        prompt=dict(
            lineage="Chinese blue-and-white porcelain painting, cobalt line work on white glaze, auspicious florals and pavilions",
            light_color="porcelain white #F8FBFE with a faint cool glaze sheen, cobalt blue #1E4E8C and #356FB0, "
                        "pale grey-blue #C9D8E8 shadows, no other hues",
            material="fine cobalt brush line work, flat white-glaze ground, underwater-glaze softness, "
                     "continuous border pattern framing the edges, glossy ceramic highlights, generous empty space",
            composition="the top 32% is plain white glaze for a two-line cobalt title; the motif — pavilion, birds, "
                        "branches, waves — sits in the lower third and along the RIGHT edge, with a continuous "
                        "decorative border running along the bottom and right, and a solid ground line at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photo realism, no warm colours, no red, "
                      "no busy pattern behind the title zone"),
        portrait=("Repaint this photo as a Chinese blue-and-white porcelain painting of the SAME person: young Chinese man, short "
                  "black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a peace "
                  "sign. Style: cobalt line work and flat blue washes on white porcelain glaze — thin even cobalt outlines, "
                  "graded blue washes inside the shape, glaze sheen, decorative floral border only at the figure's edges, "
                  "monochrome blue-and-white only, face recognisably the same person. " + BG_RULE),
    ),
    "pixel": dict(
        name="像素艺术 · 16bit",
        positioning="十六位像素艺术，低分辨率像素网格、明显方形像素、硬边、无抗锯齿、有限色盘、抖动明暗、精灵图造型",
        best_for=["游戏", "怀旧", "技术", "趣味"],
        theme=dict(ink="#FFF6DC", ink2="#C8BFA0", cream="#101A2E", accent="#6FE07A",
                   board_fill="#1B2A44", board_line="#3E5A80", board_head="#22334F",
                   board_text="#EAF2FF", board_num="#6FE07A", board_sub="#A8BBD4",
                   board_rowline="#34496B", board_dots=["#6FE07A", "#6FE0F0", "#FFD166"], veil=None),
        prompt=dict(
            lineage="16-bit pixel art game scene, low-resolution pixel grid, limited palette, dithering, sprite style",
            light_color="night forest palette: deep indigo #101A2E, moss green #2E6B4A, moonlight #FFF6DC, "
                        "torch warm #FFD166, glowing cyan #6FE0F0, dark plum shadows",
            material="visible square pixels at roughly 1:6 scale of the canvas, hard pixel edges with zero anti-aliasing, "
                     "limited 12-colour palette, ordered dithering gradients, chunky pixel foliage and rocks",
            composition="the top 32% is a flat dark pixel sky with a moon for a two-line light title; the scene — pixel "
                        "forest, castle silhouette, stream and rocks — sits in the lower third and along the RIGHT edge, "
                        "with a solid pixel ground line at the bottom right",
            negatives="no people, no text, no logo, no watermark, no smooth gradients, no photo realism, no vector shapes, "
                      "no busy detail behind the title zone"),
        portrait=("Repaint this photo as a 16-bit pixel-art game character of the SAME person: young Chinese man, short black "
                  "hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a peace sign. "
                  "Style: chunky square pixels on a coarse grid, limited 12-colour palette, hard pixel edges, zero "
                  "anti-aliasing, ordered dithering on shadows, sprite-sheet look, readable at small size, face recognisable "
                  "through the pixel abstraction. " + BG_RULE),
    ),
    "lowpoly": dict(
        name="低多边形 · 几何雕塑",
        positioning="低多边形三维艺术，低面数网格、三角形切面、平面着色、硬边折线、分层光影、几何雕塑感",
        best_for=["科技", "产品", "设计", "清爽"],
        theme=dict(ink="#22303F", ink2="#5B6B7A", cream="#F2F7FC", accent="#5A8FD8",
                   board_fill="#F9FCFF", board_line="#CBD9E6", board_head="#EEF4FA",
                   board_text="#2A3B4C", board_num="#5A8FD8", board_sub="#61748A",
                   board_rowline="#D6E2EC", board_dots=["#5A8FD8", "#5A8FD8", "#5A8FD8"], veil=None),
        prompt=dict(
            lineage="low-poly 3D geometric art, low face-count mesh, triangular facets, flat shading, faceted gradients",
            light_color="clear daylight, sky blue #7FB8E6, faceted mountain white #E8F1F8, "
                        "faceted greens #4E8F5F and #6FAF7A, warm stone #C9B08A, soft blue shadows",
            material="triangular polygons with flat per-face shading, hard folded edges, no textures, "
                     "geometric sculptural forms, crisp silhouette folds, subtle faceted colour gradients",
            composition="the top 32% is a faceted pale sky for a two-line dark title; faceted mountains, pines and a "
                        "river occupy the lower third and the RIGHT edge, with a solid faceted ground plane at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photographic texture, no smooth gradients, "
                      "no realistic foliage, no busy detail behind the title zone"),
        portrait=("Render this photo as a low-poly 3D geometric sculpture of the SAME person: young Chinese man, short black "
                  "hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a peace sign. "
                  "Style: low face-count triangular mesh, flat per-face shading, hard folded edges, no textures, faceted "
                  "gradients, geometric stylised hair and glasses, sculptural head and shoulders, face recognisable through "
                  "the faceting. " + BG_RULE),
    ),
    "chibi": dict(
        name="Q版 · 大头小身",
        positioning="Q版大头小身、圆润比例、夸张表情、可爱造型、简化结构、明亮配色、卡通轮廓、强 IP 感",
        best_for=["轻松", "日常", "教学", "IP"],
        theme=dict(ink="#3A2418", ink2="#7A5A46", cream="#FFF4E0", accent="#FF7A45",
                   board_fill="#FFFDF6", board_line="#EBD3B4", board_head="#FFF0D8",
                   board_text="#4A3120", board_num="#F2793C", board_sub="#7C5E48",
                   board_rowline="#EEDCC2", board_dots=["#FF7A45", "#FFC24B", "#FF7A45"], veil=None),
        prompt=dict(
            lineage="chibi cute cartoon art, big head small body, rounded shapes, bright warm palette, thick clean outline",
            light_color="warm sunny yellow #FFD166 and cream #FFF4E0 background, coral #FF7A45 accents, "
                        "mint #9ED9C0 and sky #8CC6EA secondary blocks, soft warm shadows",
            material="flat bright colour blocks, thick rounded cartoon outlines, simple shapes, "
                     "no texture, gentle drop shadow under objects, cheerful sticker-like finish",
            composition="the top 32% is a flat warm cream background for a two-line dark brown title; a couple of simple "
                        "rounded props (sun, hill, clouds) fill the lower third and the RIGHT edge, with a clean solid "
                        "ground line at the bottom right",
            negatives="no people, no text, no logo, no watermark, no photorealism, no detailed shading, "
                      "no dark moody tones, no busy detail behind the title zone"),
        portrait=("Repaint this photo as a chibi (Q-version) cartoon character of the SAME person: young Chinese man, short "
                  "black hair, thin black-framed glasses, light-blue denim shirt, dark canvas strap, right hand making a peace "
                  "sign. Style: big head and small body with roughly 1:1.6 head-to-body ratio, large expressive eyes behind "
                  "round glasses, simplified rounded features, thick clean dark outline, flat bright cartoon colour, "
                  "cheerful expression, sticker-like finish, still recognisably him through hair and glasses. " + BG_RULE),
    ),
}


PACKS.update(NEW_PACKS)

def api_key():
    k = os.environ.get("SENSITIME_API_KEY") or os.environ.get("SENSETIME_API_KEY")
    if k:
        return k.strip()
    p = Path.home() / ".config" / "jacob-cover" / "keys.json"
    if p.exists():
        try:
            return str((json.loads(p.read_text(encoding="utf-8")) or {}).get("SENSITIME_API_KEY") or "")
        except Exception:
            pass
    raise SystemExit("缺 SENSITIME_API_KEY")


def post(path, payload, key, timeout=300):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def download(url, out):
    raw = urllib.request.urlopen(url, timeout=180).read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print(f"    -> {out} {im.size}")


def bg_prompt(pack, aspect):
    p = pack["prompt"]
    layout = {
        "4x3": "exact 4:3 horizontal canvas. The top 40% and the LEFT half stay calm and pale: a two-line "
               "black title sits there. Keep all power in the RIGHT third and the bottom strip, with a "
               "solid standing edge at the bottom right.",
        "3x4": "exact 3:4 vertical canvas. The top 32% stays calm and pale for a two-line title; the middle "
               "is quiet; interest sits in the lower third and along the RIGHT edge, with a solid standing "
               "edge at the bottom right where a figure stands.",
        "16x9": "exact 16:9 wide canvas. The LEFT half stays calm and pale for the title column; all interest "
                "sits in the RIGHT half and along the bottom, with a solid standing edge at the bottom right.",
    }[aspect]
    return (f"A single clean background plate for a video cover. {layout} "
            f"{p['lineage']}. {p['light_color']}. {p['material']}. {p['composition']}. "
            "Absolutely no typography, no letters, no logo, no person, no frame, no panel, no window, "
            "no white card, no floating elements; this is only the empty backdrop. "
            f"{p['negatives']}.")


def make_bg(name, pack, key, force=False):
    d = STYLES / name
    for aspect, (W, H) in SIZES.items():
        out = d / f"bg-{aspect}.png"
        if out.exists() and not force:
            print(f"  [skip] {out.name}")
            continue
        for attempt in range(2):
            try:
                r = post("/images/generations",
                         {"model": MODEL, "prompt": bg_prompt(pack, aspect), "size": f"{W}x{H}"}, key)
                download(r["data"][0]["url"], out)
                break
            except Exception as e:
                print(f"  [warn] {aspect} 第 {attempt+1} 次失败：{type(e).__name__} {e}")
                time.sleep(6)


def cut_white(src, dst, tol=242):
    """本地抠像：取四角平均背景色，泛洪删掉与边界连通的同色区（可处理米白/奶油底），再内缩羽化去白边。"""
    import numpy as np
    from collections import deque
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    H, W = a.shape[:2]
    k = max(4, int(min(W, H) * 0.06))
    corners = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
                              a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    near = np.abs(a - bg).sum(axis=2) <= 34
    vis = np.zeros((H, W), dtype=bool)
    dq = deque()
    for x in range(W):
        for y in (0, H - 1):
            if near[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if near[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and near[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True; dq.append((ny, nx))
    alpha = np.where(vis, 0, 255).astype(np.uint8)
    am = Image.fromarray(alpha).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.6))
    out = im.convert("RGBA")
    out.putalpha(am)
    bbox = out.getchannel("A").getbbox()
    if bbox:
        out = out.crop(bbox)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)
    print("    -> %s %s  bg=%s" % (dst, out.size, tuple(int(v) for v in bg)))

def make_portrait(name, pack, key, force=False):
    d = STYLES / name
    raw = d / "_portrait_raw.png"
    final = d / "portrait.png"
    if final.exists() and not force:
        print("  [skip] portrait.png")
        return
    photo = next((Path(p) for p in PHOTO_CANDIDATES if Path(p).exists()), None)
    if photo is None:
        raise SystemExit("找不到原始照片")
    im = Image.open(photo).convert("RGB")
    im.thumbnail((768, 1024), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    W = (im.width // 64) * 64 or 704
    H = (im.height // 64) * 64 or 960
    r = post("/images/edits", {"model": MODEL, "prompt": pack.get("portrait_prompt") or pack.get("portrait", ""),
                               "size": f"{W}x{H}", "images": [{"image_url": uri}]}, key)
    download(r["data"][0]["url"], raw)
    rembg = Path("/tmp/segvenv/bin/python")
    if rembg.exists() and os.environ.get("REMBG_OK") == "1":
        subprocess.run([str(rembg), "-c",
                        "import sys;from rembg import remove;from PIL import Image;"
                        f"i=Image.open(r'{raw}');o=remove(i);o.save(r'{final}')"], check=True)
        print(f"    -> {final}（rembg 抠像）")
    else:
        import portrait_cutout
        portrait_cutout.cut(raw, final, 34)


def make_meta(name, pack):
    d = STYLES / name
    d.mkdir(parents=True, exist_ok=True)
    tpl = STYLES / "ghibli"
    if not (d / "font.ttf").exists() and (tpl / "font.ttf").exists():
        shutil.copy2(tpl / "font.ttf", d / "font.ttf")
    doc = {"name": pack["name"], "positioning": pack["positioning"], "best_for": pack["best_for"],
           "font": "楷体（霞鹜文楷 Medium）", "prompt": pack["prompt"],
           "portrait": {"method": "原照片图生图转该风格 + portrait_cutout 纯轮廓抠像",
                "prompt": pack.get("portrait_prompt") or pack.get("portrait", "")},
           "theme": pack.get("theme") or {"ink": "#1A1712",
                     "ink2": "#5A5248",
                     "cream": "#F3EDDF",
                     "accent": "#6E9E8B",
                     "board_fill": "#FBF6EA",
                     "board_line": "#DDD2BC",
                     "board_head": "#F4ECDA",
                     "board_text": "#4A4238",
                     "board_num": "#8E7A5C",
                     "board_sub": "#6E6455",
                     "board_rowline": "#DED2BA",
                     "board_dots": ["#C9BCA4", "#C9BCA4", "#C9BCA4"],
                     "veil": None}}
    out = d / "style.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"    -> {out}")


def sample(name):
    """用同一套内容渲染一张 sample.png，给风格板用。"""
    cfg = {"layout": "editorial", "style": name,
           "title": ["风格样例", "一句话观点"],
           "board": {"type": "card", "header": "示例 · 内容工作流", "hero": "先梳理流程",
                     "flow": ["选题", "脚本", "拍摄", "成品"]},
           "portrait": {"scale": 0.36},
           "aspects": ["3x4"], "output_dir": "/tmp/style-sample"}
    p = Path("/tmp") / f"{name}-sample.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    subprocess.run([sys.executable, str(SKILL / "layout.py"), str(p)], check=True)
    src = Path("/tmp/style-sample") / "正式封面_3x4.png"
    if src.exists():
        shutil.copy2(src, STYLES / name / "sample.png")
        print(f"    -> {STYLES/name/'sample.png'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, choices=list(PACKS))
    ap.add_argument("--portrait-only", action="store_true")
    ap.add_argument("--recut", action="store_true")
    ap.add_argument("--bg-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    pack = PACKS[a.name]
    key = api_key()
    make_meta(a.name, pack)
    if a.recut:
        import portrait_cutout
        portrait_cutout.cut(STYLES / a.name / "_portrait_raw.png",
                            STYLES / a.name / "portrait.png", 34)
        sample(a.name)
        return
    if not a.portrait_only:
        make_bg(a.name, pack, key, a.force)
    if not a.bg_only:
        make_portrait(a.name, pack, key, a.force)
    sample(a.name)
    print("done", a.name)


if __name__ == "__main__":
    main()
