#!/usr/bin/env python3
"""让 U1 把 editorial 白板卡重绘成「编辑级内容卡」——这才是中间那块真正的出图环节。

流程：
  1) 用 layout_editorial 的代码画一张“草稿卡”（文字 100% 正确、层级正确）
  2) 把草稿卡当 Image 1 交给 U1，用 oil-cover 级的提示词（纸感/微网格/淡彩雾气/
     炭黑标题 + 单一 Editorial Marker Wash + 手绘笔刷下划线/彩色 chip 步骤）重绘
  3) 存到 output_dir/board_u1_<aspect>.png，并把 board.card_image 写回 config
  4) layout_editorial 渲染时优先用这张生成卡，图标仍由代码叠加（保证对）

用法：
  python3 tools/board_u1.py --config <封面config.json> --aspect 3x4
  python3 tools/board_u1.py --config <cfg.json> --aspect 3x4 --no-write  # 只出卡不改配置
"""
import argparse, base64, io, json, time, urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys_path = HERE
import sys
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILL))

import layout_editorial as LE
import prompt_framework as PF
import sn_api


def _draft(cfg, aspect):
    """不带图标的草稿卡（图标之后由代码叠加）。"""
    style_dir = LE.STYLES / cfg["style"]
    th = LE.theme_of(style_dir)
    font_path = style_dir / "font.ttf"
    g = LE.GEO[aspect]
    cfg2 = json.loads(json.dumps(cfg, ensure_ascii=False))
    board = cfg2.setdefault("board", {})
    board.pop("icons", None)
    cfg2.pop("icons", None)
    card = LE.make_card(cfg2, aspect, g, style_dir, font_path, th, flow_max_w=None, icons=[], flat=True)
    return card.convert("RGB")


def _data_uri(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _post(payload, key, timeout=300):
    req = urllib.request.Request(
        "https://token.sensetime.com/api/v1/images/edits",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def build(cfg, aspect, out_path: Path, draft_path: Path | None = None) -> bool:
    style_dir = LE.STYLES / cfg["style"]
    board = cfg.get("board") or {}
    steps = board.get("flow") or board.get("ring") or (board.get("funnel") or {}).get("bands") or [r[-1] for r in (board.get("rows") or [])]
    shape = "flow" if board.get("flow") else "ring" if board.get("ring") else "funnel" if (board.get("funnel") or {}).get("bands") else "rows"
    prompt = PF.editorial_card_prompt(
        aspect, board.get("header", ""), board.get("hero", ""), [str(s) for s in steps], shape)
    draft = _draft(cfg, aspect)
    size = PF.CARD_U1_SIZES[aspect]
    # 草稿放大到目标输出尺寸再送，细节更稳
    tw, th_ = (int(x) for x in size.split("x"))
    draft = draft.resize((tw, th_), Image.LANCZOS)
    if draft_path:
        draft_path.parent.mkdir(parents=True, exist_ok=True)
        draft.save(draft_path)
    key = sn_api.api_key()
    if not key:
        raise SystemExit("缺 SENSITIME_API_KEY")
    model = sn_api.IMAGE_MODEL
    payload = {"model": model, "prompt": prompt, "size": size,
               "images": [{"image_url": _data_uri(draft)}]}
    t0 = time.time(); last = None
    for attempt in range(3):
        try:
            d = _post(payload, key)
            url = d["data"][0]["url"]
            raw = urllib.request.urlopen(url, timeout=240).read()
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            im.save(out_path)
            print(f"  [u1] {aspect} 白板卡 {im.size}（{time.time()-t0:.0f}s）-> {out_path}")
            return True
        except Exception as e:
            last = e
            print(f"  [warn] U1 白板重绘第 {attempt+1}/3 次失败：{type(e).__name__} {str(e)[:120]}")
            time.sleep(6)
    print(f"  [warn] U1 白板重绘最终失败：{last}")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--aspect", default="3x4", choices=list(LE.SIZES))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--draft-out", type=Path, default=None)
    ap.add_argument("--prompt-out", type=Path, default=None)
    a = ap.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    out_dir = Path(cfg.get("output_dir", str(a.config.parent)))
    if "<视频名>" in str(out_dir) and cfg.get("video"):
        out_dir = Path(str(out_dir).replace("<视频名>", Path(cfg["video"]).stem))
    out_path = out_dir / f"board_u1_{a.aspect}.png"
    draft_path = a.draft_out or (out_dir / f"board_draft_{a.aspect}.png")
    if a.prompt_out:
        board = cfg.get("board") or {}
        steps = board.get("flow") or board.get("ring") or (board.get("funnel") or {}).get("bands") or []
        shape = "flow" if board.get("flow") else "ring" if board.get("ring") else "funnel" if (board.get("funnel") or {}).get("bands") else "rows"
        from tools import prompt_framework as _PF
        a.prompt_out.parent.mkdir(parents=True, exist_ok=True)
        a.prompt_out.write_text(_PF.editorial_card_prompt(a.aspect, board.get("header",""), board.get("hero",""), [str(x) for x in steps], shape), encoding="utf-8")
        print(f"  [prompt] -> {a.prompt_out} ({len(a.prompt_out.read_text(encoding='utf-8'))} chars)")
    ok = build(cfg, a.aspect, out_path, draft_path)
    if ok and not a.no_write:
        board = cfg.setdefault("board", {})
        ci = board.get("card_image")
        if not isinstance(ci, dict):
            ci = {}
        ci[a.aspect] = str(out_path)
        board["card_image"] = ci
        a.config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  [config] board.card_image[{a.aspect}] = {out_path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
