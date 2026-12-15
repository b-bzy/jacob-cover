#!/usr/bin/env python3
"""按场景清单出背景（SenseNova 文生图），一场景一画幅或三画幅。

与 build_scenes.py 的区别：
  build_scenes.py  程序化占位（画不出交付级，只调版式）
  gen_scenes.py    真生图，交付用

用法：
  python3 tools/gen_scenes.py --scene sea-island --aspect 3x4
  python3 tools/gen_scenes.py --scene all --aspect 3x4
  python3 tools/gen_scenes.py --scene all                # 三画幅全出

Key 读取顺序（只读名字，不回显、不落盘）：
  SENSITIME_API_KEY 环境变量 → ~/.dsh/.credentials.yaml 里的同名条目
"""
import argparse, io, json, os, sys, time, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
sys.path.insert(0, str(HERE))
import sn_api  # noqa: E402
API = "https://token.sensetime.com/api/v1"
MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")
SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}

NEG = ("no text, no letters, no watermark, no signature, no logo, no people, no faces, "
       "no hands, no UI, no frames, no borders, no photograph, no 3D render, "
       "no neon, no heavy vignette, no oversaturated sky, no dark mass behind the title zone")

LAYOUT = {
    "4x3": ("exact 4:3 horizontal canvas. The LEFT half and the top 40% stay almost empty and pale: "
            "a two-line black title and a cream panel will cover them. All interest in the RIGHT "
            "third and the bottom strip, with a solid ground edge at the bottom right."),
    "3x4": ("exact 3:4 vertical canvas. The top 35% stays nearly empty and pale for a title; the "
            "middle is quiet; all interest sits in the lower third and at the RIGHT edge, with a "
            "solid ground edge at the bottom right where a character stands."),
    "16x9": ("exact 16:9 wide canvas. The LEFT half stays nearly empty and pale for a title column; "
             "all interest sits in the RIGHT half and along the bottom, with a solid ground edge at "
             "the bottom right."),
}

SCENE_PROMPT = {
    "sea-island": "a calm turquoise sea with the horizon low in the frame, soft specular glints "
                  "on the water, a small rocky islet on the RIGHT edge, layered cumulus clouds "
                  "drifting across the upper sky, warm late-afternoon light",
    "forest-glade": "a quiet forest clearing, tall trunks and leafy canopies framing the RIGHT and "
                    "BOTTOM edges, dappled light through leaves, a grassy slope as a standing ground "
                    "at the bottom right, a hazy distant tree line",
    "sky-birds": "a wide open sky with layered cumulus clouds and three small birds, a faint "
                 "mountain line low on the horizon, the upper left nearly empty pale sky",
    "rain-town": "a rainy old town, low tiled rooftops in silhouette along the bottom, fine rain "
                 "streaks, mist over distant hills, muted desaturated palette, a wet street edge "
                 "at the bottom right",
    "night-moon": "a calm deep-blue night sky, a full moon at upper right with a soft halo, thin "
                  "lit clouds, a dark ridge silhouette along the bottom, a dark slope as a standing "
                  "ground at the bottom right",
    "tunnel-road": "a road entering a hillside tunnel, warm light at the tunnel mouth, forested "
                   "slopes on both sides, an empty road surface as a standing ground at the bottom right",
    "flower-field": "a wildflower meadow on soft rolling hills, a band of flowers along the bottom, "
                    "one lone round tree on the far RIGHT, a high pale sky",
    "valley-river": "a shallow river valley, water winding between stones, a rocky bank as a "
                    "standing ground at the bottom right, forest walls on both sides, mist beyond",
    "snow-hill": "gentle snow hills under a low sun, bare trees on the RIGHT edge, a soft blue-grey "
                 "palette, a clean pale sky on the left, a snow slope as a standing ground",
    "city-dusk": "a quiet street at dusk, low buildings with warm windows along the bottom, a "
                 "street edge as a standing ground at the bottom right, hazy sky, muted warm palette",
}


def api_key():
    k = os.environ.get("SENSITIME_API_KEY") or os.environ.get("SENSETIME_API_KEY")
    if k:
        return k.strip()
    import json
    local = Path.home() / ".config" / "jacob-cover" / "keys.json"
    if local.exists():
        try:
            doc = json.loads(local.read_text(encoding="utf-8"))
        except Exception:
            doc = {}
        for n in ("SENSITIME_API_KEY", "SENSETIME_API_KEY", "sensitime_api_key"):
            if doc.get(n):
                return str(doc[n]).strip()
    p = Path.home() / ".dsh/.credentials.yaml"
    if p.exists():
        for line in p.read_text().splitlines():
            s = line.strip()
            for name in ("SENSITIME_API_KEY", "SENSETIME_API_KEY"):
                if s.startswith(name + ":"):
                    return s.split(":", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("缺 SENSITIME_API_KEY：export 或写进 ~/.dsh/.credentials.yaml")


def style_doc(style):
    p = STYLES / style / "style.json"
    return json.loads(p.read_text()) if p.exists() else {}


def build_prompt(style, scene, aspect):
    """六段式骨架：画幅 / 预留区 / 落脚地 / 场景 / 光色 / 材质 / 禁令。"""
    import prompt_framework
    return prompt_framework.scene_prompt(style_doc(style), SCENE_PROMPT[scene], aspect)


def HEAD_LAYOUT(aspect):
    return LAYOUT[aspect]


def _post(path, payload, key, timeout=300):
    sn_api.ensure_image_model(payload.get("model", MODEL))
    req = urllib.request.Request(
        API + path, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    print(f"    api {time.time() - t0:.0f}s")
    return data


def _download(url, out):
    with urllib.request.urlopen(url, timeout=180) as r:
        raw = r.read()
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"    -> {out} {img.size}")


def gen(style, scene, aspect, key, retries=2):
    W, H = SIZES[aspect]
    out = STYLES / style / "scenes" / scene / f"bg-{aspect}.png"
    pr = build_prompt(style, scene, aspect)
    for attempt in range(retries + 1):
        try:
            d = _post("/images/generations",
                      {"model": MODEL, "prompt": pr, "size": f"{W}x{H}"}, key)
            _download(d["data"][0]["url"], out)
            return True
        except Exception as e:
            print(f"    ! {scene}/{aspect} 第 {attempt + 1} 次失败：{type(e).__name__} {e}")
            time.sleep(8)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="ghibli")
    ap.add_argument("--scene", default="all")
    ap.add_argument("--aspect", default=None)
    a = ap.parse_args()
    key = api_key()
    scenes = list(SCENE_PROMPT) if a.scene == "all" else [a.scene]
    aspects = [a.aspect] if a.aspect else ["4x3", "3x4", "16x9"]
    ok, fail = [], []
    for sc in scenes:
        for asp in aspects:
            print(f"  [{sc}/{asp}]")
            (ok if gen(a.style, sc, asp, key) else fail).append(f"{sc}/{asp}")
    print(f"done ok={len(ok)} fail={len(fail)}")
    if fail:
        print("失败：", ", ".join(fail))
        sys.exit(1)


if __name__ == "__main__":
    main()
