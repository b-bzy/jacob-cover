#!/usr/bin/env python3
"""用 SenseNova 生图模型出风格包的背景 / 人像。

背景：/images/generations 文生图（三画幅各一张，尺寸须 64 的倍数）
人像：/images/edits 图生图（原照片 → 该风格角色），之后由 rembg 抠像

用法：
  python3 tools/gen_images.py --style ink --what bg --aspect 4x3
  python3 tools/gen_images.py --style ink --what bg          # 三画幅全出
  python3 tools/gen_images.py --style ink --what portrait    # 只出人像

key 只从环境变量 SENSITIME_API_KEY 读，不落盘、不回显。
"""
import argparse, base64, io, json, os, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STYLES = SKILL / "styles"
sys.path.insert(0, str(HERE))
import sn_api  # noqa: E402
API = "https://token.sensetime.com/api/v1"
MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")
SIZES = {"4x3": (1280, 960), "3x4": (960, 1280), "16x9": (2048, 1152)}
PHOTO = Path("/Users/jacob/Desktop/Jacob-自媒体/已发布|OPC工作台-2026-12-13/"
             "05_过程素材/02_人像与抠图/原始照片.jpg")

NEG = ("no text, no letters, no watermark, no signature, no seal, no logo, "
       "no people, no faces, no hands, no UI, no frames, no borders, "
       "no photograph, no 3D render, no plastic gradient orbs, no neon, no heavy vignette")


def prompt_bg(style, aspect):
    """从 style.json 的 prompt 段取描述，拼成该画幅的背景提示词。"""
    doc = json.loads((STYLES / style / "style.json").read_text()) if (STYLES / style / "style.json").exists() else {}
    p = doc.get("prompt", {})
    head = ", ".join(x for x in [p.get("lineage"), p.get("light_color"), p.get("material")] if x)
    comp = p.get("composition", "")
    neg = p.get("negatives", "")
    layout = {
        "4x3": ("exact 4:3 horizontal canvas. Composition: the upper 40% and the whole LEFT half "
                "must stay almost empty and pale so a two-line black title and a cream panel can sit "
                "on top; put the only visual interest in the RIGHT third and the bottom strip. "),
        "3x4": ("exact 3:4 vertical canvas. Composition: the top 35% stays nearly empty and pale "
                "(title goes there), the middle is quiet, the interest sits in the lower third and "
                "the RIGHT edge. "),
        "16x9": ("exact 16:9 wide canvas. Composition: the LEFT half stays nearly empty and pale "
                 "(title column), all the interest sits in the RIGHT half and along the bottom. "),
    }[aspect]
    return " ".join(x for x in [
        "A single clean background plate for a video cover. " + layout,
        head + ". " if head else "",
        comp + ". " if comp else "",
        "Absolutely no typography, no text, no logo, no person, no frame, no panel, no window, "
        "no white card, no floating elements; this is only the empty backdrop. ",
        (neg + ". ") if neg else "",
        NEG + ".",
    ] if x)


def portrait_prompt(style):
    base = ("Turn this photo into a stylized character portrait of the same person: short black hair, "
            "thin black-framed glasses, light-blue denim shirt, dark canvas strap across the chest, "
            "right hand making a peace sign, upper body, facing camera, gentle smile. ")
    if style == "ink":
        return base + ("Style: Chinese ink-wash 淡彩 hand painting — thin dark ink contour lines with "
                       "brush-width variation, very pale diluted pigment (pale ochre skin, indigo denim), "
                       "soft watercolor bleeding, rice-paper texture, low saturation, airy and light. "
                       "Plain pure white background, no scenery, no text.")
    return base + ("Style: Studio Ghibli style cel-shaded anime portrait, warm side light, thin ink linework, "
                   "soft watercolor shading, plain pure white background, no scenery, no text.")


def _post(path, payload, timeout=240):
    sn_api.ensure_image_model(payload.get("model", MODEL))
    key = os.environ.get("SENSITIME_API_KEY")
    if not key:
        import json
        local = Path.home() / ".config" / "jacob-cover" / "keys.json"
        if local.exists():
            try:
                key = (json.loads(local.read_text(encoding="utf-8")) or {}).get("SENSITIME_API_KEY")
            except Exception:
                key = None
    if not key:
        raise SystemExit("缺 SENSITIME_API_KEY（export 或写进 ~/.config/jacob-cover/keys.json）")
    req = urllib.request.Request(
        API + path, data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    print(f"    api {time.time()-t0:.0f}s")
    return data


def _download(url, out):
    from PIL import Image
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    img = Image.open(io.BytesIO(data)).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"    -> {out} {img.size}")


def gen_bg(style, aspect):
    W, H = SIZES[aspect]
    out = STYLES / style / f"bg-{aspect}.png"
    print(f"  [{style}/{aspect}] {W}x{H}")
    d = _post("/images/generations", {"model": MODEL, "prompt": prompt_bg(style, aspect),
                                      "size": f"{W}x{H}"})
    _download(d["data"][0]["url"], out)


def gen_portrait(style):
    from PIL import Image
    im = Image.open(PHOTO).convert("RGB")
    im.thumbnail((768, 1024), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    # 尺寸要是 64 的倍数
    W = (im.width // 64) * 64 or 768
    H = (im.height // 64) * 64 or 1024
    print(f"  [{style}/portrait] edits {W}x{H}")
    d = _post("/images/edits", {"model": MODEL, "prompt": portrait_prompt(style),
                                "size": f"{W}x{H}",
                                "images": [{"image_url": "data:image/png;base64," + b64}]})
    out = STYLES / style / "_portrait_raw.png"
    _download(d["data"][0]["url"], out)
    print(f"    raw -> {out}（还需 rembg 抠像：python3 tools/gen_images.py --cut {out} "
          f"--to styles/{style}/portrait.png）")


def cut(src, dst):
    from rembg import remove, new_session
    from PIL import Image
    sess = new_session("u2net")
    im = Image.open(src).convert("RGB")
    out = remove(im, session=sess, post_process_mask=True)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    out.save(dst)
    print(f"  抠像 -> {dst} {out.size}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", required=True)
    ap.add_argument("--what", choices=["bg", "portrait"], default="bg")
    ap.add_argument("--aspect", default=None)
    ap.add_argument("--cut", default=None)
    ap.add_argument("--to", default=None)
    a = ap.parse_args()
    if a.cut:
        cut(a.cut, a.to)
        return
    if a.what == "bg":
        for asp in ([a.aspect] if a.aspect else ["4x3", "3x4", "16x9"]):
            gen_bg(a.style, asp)
    else:
        gen_portrait(a.style)


if __name__ == "__main__":
    main()
