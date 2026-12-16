#!/usr/bin/env python3
"""按参考照片做风格渲染：把一张真实风景照，重绘成风格包画风的三画幅背景。

为什么用它：写 prompt 生成"某某场景"经常跑偏；给一张参考照片做图生图，
构图/光影/元素都能守住，只换画风——这就是「用风景参考图出底图」的做法。

用法：
  # 单张
  python3 tools/ref_style_scenes.py --ref "参考/01_柏树环山路.jpg" --style ghibli --name tuscany-road
  # 一个目录里的全部
  python3 tools/ref_style_scenes.py --ref-dir "_公共/素材库/风景参考" --style ghibli
  # 只出某一画幅 / 覆盖已有
  python3 tools/ref_style_scenes.py --ref x.jpg --style ghibli --aspect 3x4 --force

产出：
  styles/<style>/scenes/<name>/bg-{4x3,3x4,16x9}.png
  styles/<style>/scenes/scenes.json 里登记 name（若有关联场景 id）
"""
import argparse, base64, io, json, os, time, urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
API = "https://token.sensetime.com/api/v1"
MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")
SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}

RESERVE = {
    "4x3": "Keep the top 40% and the LEFT half calm, pale and empty — a two-line black title and a "
           "cream panel sit there. Keep the solid ground edge at the BOTTOM-RIGHT.",
    "3x4": "Keep the top 32% calm, pale and empty for a two-line title, and keep a solid ground edge "
           "at the BOTTOM-RIGHT where a figure stands.",
    "16x9": "Keep the LEFT half calm, pale and empty for a title column, and keep a solid ground edge "
            "at the BOTTOM-RIGHT.",
}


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


def style_doc(style):
    p = STYLES / style / "style.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def prompt_for(style, aspect):
    doc = style_doc(style)
    d = doc.get("prompt", {}) or {}
    hint = str(doc.get("ref_hint") or "").strip()
    lineage = d.get("lineage", "hand-painted watercolor illustration")
    light = d.get("light_color", "")
    material = d.get("material", "")
    return (
        "Repaint the reference photograph as a single clean BACKGROUND PLATE for a video cover, "
        f"in the art style of: {lineage}. "
        "Keep the photograph's real composition, terrain, road/tree layout and time-of-day light; "
        "translate the photo into hand-painted illustration — visible brushwork and paper grain, "
        "flat soft washes, thin outline only where it helps, no photographic detail, no lens blur, "
        "no bokeh. "
        f"{light} {material} "
        f"{RESERVE[aspect]} "
        "Remove every person, vehicle, animal, signboard, lettering, watermark, UI and frame; "
        "remove any text on buildings or roads. "
        "Absolutely no typography, no letters, no logo, no frame, no panel, no white card, "
        "no arrows, no page numbers, no UI overlay, no image-gallery chrome. "
        + (hint + " " if hint else "") +
        "Result is only the empty hand-painted backdrop."
    )


def data_uri(path: Path, ui_crop: bool = True) -> str:
    im = Image.open(path).convert("RGB")
    if ui_crop:
        w, h = im.size
        im = im.crop((int(w * 0.07), int(h * 0.035), int(w * 0.93), int(h * 0.965)))
    im.thumbnail((1280, 1280), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def post(payload, key, timeout=420):
    req = urllib.request.Request(API + "/images/edits", data=json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def download(url, out):
    raw = urllib.request.urlopen(url, timeout=240).read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print(f"    -> {out} {im.size}")


def make(ref: Path, style: str, name: str, aspects, key, force=False):
    for aspect in aspects:
        W, H = SIZES[aspect]
        out = STYLES / style / "scenes" / name / f"bg-{aspect}.png"
        if out.exists() and not force:
            print(f"  [skip] {out.relative_to(SKILL)}")
            continue
        payload = {"model": MODEL, "prompt": prompt_for(style, aspect), "size": f"{W}x{H}",
                   "images": [{"image_url": data_uri(ref)}]}
        for attempt in range(2):
            try:
                r = post(payload, key)
                download(r["data"][0]["url"], out)
                break
            except Exception as e:
                print(f"  [warn] {name}/{aspect} 第 {attempt+1} 次失败：{type(e).__name__} {str(e)[:120]}")
                time.sleep(6)


def slug(path: Path) -> str:
    base = path.stem
    # 去掉序号前缀，保留中文/拼音
    parts = base.split("_", 1)
    return parts[1] if len(parts) == 2 and parts[0].isdigit() else base


def register(style: str, name: str, origin: str):
    p = STYLES / style / "scenes" / "scenes.json"
    if not p.exists():
        return
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    scenes = doc.setdefault("scenes", {})
    if name not in scenes:
        scenes[name] = {"name": name, "mood": "参考照片重绘", "aspects": ["4x3", "3x4", "16x9"],
                        "source": origin, "last_used": None}
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"    + scenes.json: {name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", type=Path, default=None)
    ap.add_argument("--ref-dir", type=Path, default=None)
    ap.add_argument("--style", default="ghibli")
    ap.add_argument("--name", default=None)
    ap.add_argument("--aspect", default="4x3,3x4,16x9")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    aspects = [x.strip() for x in a.aspect.split(",") if x.strip() in SIZES]
    key = api_key()
    refs = [a.ref] if a.ref else sorted(
        p for p in Path(a.ref_dir or ".").glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    if not refs:
        raise SystemExit("没有参考图")
    for ref in refs:
        name = a.name or slug(ref)
        print(f"\n[{name}] <- {ref.name}")
        make(ref, a.style, name, aspects, key, a.force)
        register(a.style, name, ref.name)
    print("\ndone")


if __name__ == "__main__":
    main()
