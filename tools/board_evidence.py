#!/usr/bin/env python3
"""证据白板：从视频里抽帧，让多模态模型挑出最有说服力的一块画面，裁成白板内容。

流程（与 oil-cover 的选帧逻辑同源，只把"整屏证据"换成"一块内容板块"）：
  1. 本地预筛：ffmpeg 降采样扫全片，按清晰度/亮度/内容度硬过滤，分桶取每桶最清晰的一帧
  2. 多模态选块：DeepSeek flash 看候选帧，选出「最能证明主题的一块」，给出裁切框
  3. 裁块落盘：evidence_raw_<aspect>.png（原样裁块）
  4. U1 重绘（默认开）：用 SenseNova U1-Pro 把裁块重绘成"编辑级内容卡"（小眉标+细线+超大标题+大字要点）；--no-rebuild 保留原样；
     默认保留真实裁块（内容保真优先），风格统一由 tools/evidence_style.py 负责

用法：
  python3 tools/board_evidence.py --video <视频> --aspect 4x3
  python3 tools/board_evidence.py --video <视频> --aspect 3x4 --frame-count 6 --header "实测 · 三栏"
"""
import argparse, base64, io, json, os, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILL))
import sn_api  # noqa: E402
import prompt_framework  # noqa: E402
import layout  # noqa: E402


def ffmpeg_bin():
    return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def probe_duration(video):
    out = subprocess.run([shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe", "-v", "error",
                          "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip() or 0)


def scan(video, out, fps, width=384):
    scan_dir = out / "scan"; scan_dir.mkdir(parents=True, exist_ok=True)
    for f in scan_dir.glob("scan_*.jpg"):
        f.unlink()
    subprocess.run([ffmpeg_bin(), "-y", "-v", "error", "-i", str(video),
                    "-vf", f"fps={fps},scale={width}:-2", "-q:v", "5", "-an",
                    str(scan_dir / "scan_%05d.jpg")], check=True)
    return sorted(scan_dir.glob("scan_*.jpg"))


def pick(files, out, fps, duration, want):
    import numpy as np
    from PIL import Image
    scores = []
    for idx, p in enumerate(files):
        with Image.open(p) as im:
            g = np.asarray(im.convert("L"), dtype=np.float32)
        lap = (4.0 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
        ts = idx / fps
        if duration > 0.1:
            ts = min(ts, duration - 0.05)
        scores.append({"ts": round(ts, 2), "mean": float(g.mean()), "std": float(g.std()),
                       "sharp": float(lap.var())})
    pool = [s for s in scores if 15 <= s["mean"] <= 248 and s["std"] >= 8] or scores
    seg = duration / want if duration > 0 else 1
    picks = []
    for b in range(want):
        lo, hi = b * seg, (b + 1) * seg
        bucket = [s for s in pool if lo <= s["ts"] < hi]
        if bucket:
            picks.append(max(bucket, key=lambda s: s["sharp"]))
    chosen = {p["ts"] for p in picks}
    for s in sorted(pool, key=lambda s: s["sharp"], reverse=True):
        if len(picks) >= want:
            break
        if s["ts"] not in chosen:
            picks.append(s); chosen.add(s["ts"])
    picks.sort(key=lambda s: s["ts"])
    (out / "frame_selection_local.json").write_text(json.dumps(
        {"scan_fps": fps, "sampled": len(scores), "picked": [p["ts"] for p in picks],
         "detail": picks}, ensure_ascii=False, indent=2), encoding="utf-8")
    return picks


def extract(video, ts, dst):
    subprocess.run([ffmpeg_bin(), "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", "scale=1280:-2", "-q:v", "2", str(dst)], check=True)


def clamp_box(box):
    x = max(0.0, min(0.95, float(box.get("x", 0))))
    y = max(0.0, min(0.95, float(box.get("y", 0))))
    w = max(0.12, min(1.0 - x, float(box.get("w", 0.8))))
    h = max(0.12, min(1.0 - y, float(box.get("h", 0.6))))
    return x, y, w, h


def center_crop(img, ratio):
    from PIL import Image
    w, h = img.size
    if w / h > ratio:
        nw = int(h * ratio)
        return img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    nh = int(w / ratio)
    return img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))


PROMPT_FRAMEWORK = True  # 提示词改由 tools/prompt_framework.py 生成


def _data_uri(path: Path) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    # 长边不超过 1280，控制请求体
    im.thumbnail((1280, 1280), Image.LANCZOS)
    # 短边至少 320：过小的裁块会被接口 400 拒绝
    if min(im.size) < 320:
        k = 320 / min(im.size)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def rebuild_board(raw_crop: Path, aspect: str, header: str, out: Path, model: str, headline: str = "") -> bool:
    """U1 把裁块重绘成干净的内容卡。失败返回 False（保留原始裁块）。"""
    key = sn_api.api_key()
    if not key:
        print("[warn] 缺 SENSITIME_API_KEY，跳过 U1 重绘，用原始裁块", file=sys.stderr)
        return False
    try:
        sn_api.ensure_image_model(model)
    except Exception as e:
        print(f"[warn] {e}", file=sys.stderr)
        return False
    prompt = prompt_framework.evidence_rebuild_prompt(aspect, header, headline)
    size = prompt_framework.BOARD_SIZES[aspect]
    payload = {"model": model, "prompt": prompt, "size": size,
               "images": [{"image_url": _data_uri(raw_crop)}]}
    req = urllib.request.Request(
        "https://token.sensetime.com/api/v1/images/edits",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.time()
    last_err = None
    d = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="ignore")[:300]
            last_err = f"HTTP {e.code}: {body}"
            print(f"  [warn] U1 重绘失败（第 {attempt+1}/3 次）{last_err}", file=sys.stderr)
            time.sleep(5)
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            print(f"  [warn] U1 重绘失败（第 {attempt+1}/3 次）{last_err}", file=sys.stderr)
            time.sleep(5)
    if d is None:
        print(f"[warn] U1 重绘最终失败：{last_err}", file=sys.stderr)
        return False
    url = d["data"][0]["url"]
    raw = urllib.request.urlopen(url, timeout=180).read()
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im.save(out)
    print(f"  U1 重绘 {aspect}: {im.size}（{time.time()-t0:.0f}s）-> {out}")
    return True



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--aspect", default="4x3", choices=list(layout.ASPECTS))
    ap.add_argument("--frame-count", type=int, default=8)
    ap.add_argument("--scan-fps", type=float, default=0.0)
    ap.add_argument("--header", default="")
    ap.add_argument("--model", default=sn_api.CHAT_MODEL)
    ap.add_argument("--no-model", action="store_true", help="只做本地预筛，不调多模态")
    ap.add_argument("--frame", type=int, default=0, help="手动指定候选帧序号（1 起），跳过模型")
    ap.add_argument("--box", default="", help='手动裁框 "x,y,w,h"（归一化 0-1），跳过模型')
    ap.add_argument("--tighten", action=argparse.BooleanOptionalAction, default=True,
                    help="第二轮把选中的块再抠紧到单张卡片（默认开）")
    ap.add_argument("--rebuild", action=argparse.BooleanOptionalAction, default=True,
                    help="用 U1-Pro 把裁块重绘成编辑级内容卡（默认开；--no-rebuild 保留真实裁块，可再跑 evidence_style 只统一画风）")
    ap.add_argument("--rebuild-model", default=sn_api.IMAGE_MODEL)
    ap.add_argument("--headline", default="", help="重绘时作为卡片超大标题的原文（必须逐字来自裁块）")
    a = ap.parse_args()

    if not a.video.exists():
        sys.exit(f"视频不存在：{a.video}")
    out = a.out or a.video.with_name(a.video.stem + ".frames")
    out.mkdir(parents=True, exist_ok=True)

    duration = probe_duration(a.video)
    scan_fps = a.scan_fps or (2.0 if duration <= 300 else 1.0)
    files = scan(a.video, out, scan_fps)
    picks = pick(files, out, scan_fps, duration, max(2, a.frame_count))

    frames_dir = out / "frames"; frames_dir.mkdir(exist_ok=True)
    labels, paths = [], []
    for i, p in enumerate(picks, 1):
        dst = frames_dir / f"F{i}.jpg"
        extract(a.video, p["ts"], dst)
        labels.append(f"F{i} @ {p['ts']:.1f}s")
        paths.append(dst)

    chosen = paths[0]; crop = (0, 0, 1, 1); header = a.header; reason = "模型未参与：取最清晰帧"
    manual = bool(a.frame or a.box)
    if manual:
        idx = max(1, min(len(paths), a.frame or 1))
        chosen = paths[idx - 1]
        if a.box:
            vals = [float(v) for v in a.box.split(",")]
            if len(vals) != 4:
                sys.exit('--box 需要 "x,y,w,h" 四个数')
            crop = clamp_box({"x": vals[0], "y": vals[1], "w": vals[2], "h": vals[3]})
        reason = "手动指定"
    elif not a.no_model:
        text = sn_api.chat_vision(prompt_framework.evidence_prompt("\n".join(labels)), paths,
                                  model=a.model, temperature=0.2, max_tokens=16000,
                                  timeout=300, response_format={"type": "json_object"})
        try:
            data = sn_api.extract_json(text)
            idx = int(str(data.get("frame", "F1")).strip().lstrip("Ff") or 1)
            idx = max(1, min(len(paths), idx))
            chosen = paths[idx - 1]
            crop = clamp_box(data.get("crop") or {})
            x, y, w, h = crop
            pad = 0.05
            # 外扩 5% 但必须裁回 [0,1]：右/下越界会被硬拉回，不再出画
            x2 = max(0.0, x - pad)
            y2 = max(0.0, y - pad)
            w2 = min(1.0 - x2, w + 2 * pad)
            h2 = min(1.0 - y2, h + 2 * pad)
            crop = (x2, y2, w2, h2)
            header = a.header or str(data.get("header", "")).strip()[:14]
            reason = str(data.get("reason", ""))[:200]
        except Exception as e:
            (out / "model_raw.txt").write_text(text or "", encoding="utf-8")
            print(f"[warn] 模型输出解析失败（{e}），原文见 {out/'model_raw.txt'}；用最清晰帧整幅", file=sys.stderr)

    from PIL import Image
    with Image.open(chosen) as im:
        im = im.convert("RGB")
        w, h = im.size
        x, y, cw, ch = crop
        box = (int(x * w), int(y * h), int((x + cw) * w), int((y + ch) * h))
        block = im.crop(box)
        raw_evidence = out / f"evidence_raw_{a.aspect}.png"
        block.save(raw_evidence)
        tight_done = False
        if getattr(a, "tighten", True) and not a.no_model and not a.frame and not a.box:
            try:
                tt = ""
                for _ in range(2):
                    tt = sn_api.chat_vision(prompt_framework.tighten_prompt(header), [raw_evidence],
                                            model=a.model, max_tokens=4000, timeout=180,
                                            response_format={"type": "json_object"})
                    if tt and tt.strip():
                        break
                dd = sn_api.extract_json(tt)
                tb = clamp_box(dd)
                tx, ty, tw, th = tb
                if 0.12 <= tw <= 0.99 and 0.12 <= th <= 0.99 and tw * th < 0.95:
                    pad2 = 0.02
                    x3 = max(0.0, tx - pad2); y3 = max(0.0, ty - pad2)
                    w3 = min(1.0 - x3, tw + 2 * pad2); h3 = min(1.0 - y3, th + 2 * pad2)
                    bw, bh = block.size
                    block = block.crop((int(x3 * bw), int(y3 * bh),
                                        int((x3 + w3) * bw), int((y3 + h3) * bh)))
                    block.save(raw_evidence)
                    tight_done = True
            except Exception as e:
                print(f"[warn] tighten 失败（{type(e).__name__}），保留第一轮裁块", file=sys.stderr)
        evidence = raw_evidence
        rebuilt = False
        if a.rebuild:
            rebuilt = rebuild_board(raw_evidence, a.aspect, header, out / f"evidence_{a.aspect}.png", a.rebuild_model, a.headline)
            if rebuilt:
                evidence = out / f"evidence_{a.aspect}.png"

    meta = {"video": str(a.video), "aspect": a.aspect, "block_ratio": round(block.width / block.height, 3),
            "model": None if a.no_model else a.model, "frame": Path(chosen).stem,
            "crop": dict(zip(("x", "y", "w", "h"), crop)), "header": header,
            "reason": reason, "evidence": str(evidence),
            "raw_evidence": str(raw_evidence), "tightened": tight_done, "rebuilt": bool(rebuilt),
            "rebuild_model": a.rebuild_model if rebuilt else None}
    (out / "board_evidence.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    snippet = {"board": {"type": "evidence", "image": str(evidence), "header": header or "要点 · 一张图"}}
    print(json.dumps({"meta": meta, "config": snippet}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
