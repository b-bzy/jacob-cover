#!/usr/bin/env python3
"""jacob-cover 脚本模式：一条视频/一份稿 → 三画幅封面，可无人值守。

链路：
  字幕/文稿 → DeepSeek V4.1 Flash（SenseNova 对话接口）判形态、断标题、选场景/图标
           → 写 config.json（作者定稿标题逐字锁定）
           → 缺场景背景时用 SenseNova U1-Pro 补三画幅
           → layout.py（内含 guard）出图 → board_check.py 几何体检

沿用 skill 既有工具，不重复实现：
  tools/sn_api.py        对话/多模态
  tools/board_evidence.py 证据白板选块
  tools/guard.py         只补缺（layout 自动跑）
  tools/board_check.py   几何体检

用法：
  python3 tools/script_mode.py --video "…/x.mp4" --subtitle "…/V1.md" \
      --title "第一行|第二行"
  不给 --title：打印 3 个候选后退出（码 3），由作者定稿。
  离线自测：--analysis-json fake.json --no-render
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import sn_api  # noqa: E402

STYLES = SKILL / "styles"
ICONS = SKILL / "icons"
ASPECTS = ("4x3", "3x4", "16x9")


def load_state():
    try:
        return json.loads((SKILL / "state.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


# 2026-12-16 作者要求：抽帧/证据白板重新启用（默认开；state.json 显式 false 才关闭）。
EVIDENCE_ENABLED = bool(load_state().get("evidence_enabled", True))


def read_transcript(path):
    """srt / ass / txt / md → 纯文本。"""
    import re
    raw = Path(path).read_text(encoding="utf-8", errors="ignore")
    ext = Path(path).suffix.lower()
    if ext == ".srt":
        keep = [ln.strip() for ln in raw.splitlines()
                if ln.strip() and not re.match(r"^\d+(\.\d+)?$", ln.strip())
                and "-->" not in ln]
        return "\n".join(keep)
    if ext == ".ass":
        out = []
        for ln in raw.splitlines():
            if ln.strip().lower().startswith("dialogue:"):
                parts = ln.split(",", 9)
                if len(parts) == 10:
                    out.append(re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", " "))
        return "\n".join(out)
    return raw


def style_doc(style):
    p = STYLES / style / "style.json"
    return json.loads(p.read_text()) if p.exists() else {}


def scene_list(style):
    p = STYLES / style / "scenes" / "scenes.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text()).get("scenes", {})
    return [{"id": k, "name": v.get("name", k), "mood": v.get("mood", "")}
            for k, v in doc.items() if k != "_placeholder"]


def icon_list():
    return [f.name for f in sorted(ICONS.glob("*.png"))]


def sample_frames(video, work, n=6):
    """均匀抽 n 帧低分辨率候选，给分析模型看“视频里有没有真实界面证据”。"""
    out = work / "probe_frames"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("F*.jpg"):
        f.unlink()
    try:
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", str(video)], text=True).strip())
    except Exception:
        dur = 0.0
    if dur <= 0:
        return []
    frames = []
    for i in range(n):
        ts = dur * (i + 0.5) / n
        p = out / f"F{i+1}.jpg"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", f"{ts:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=640:-2", str(p)], check=False)
        if p.exists():
            frames.append({"label": f"F{i+1}", "path": str(p), "ts": round(ts, 1)})
    return frames


def build_messages(args, transcript, style, scenes, icons, has_video, frames=None):
    doc = style_doc(style)
    if args.title_lines:
        title_rule = (f'标题由作者定稿："{"|".join(args.title_lines)}"。你只给断行建议，'
                      "一个字都不许改；英文名/版本号不许从中间断。")
    else:
        title_rule = ("标题未定稿：给 3 个候选，每个两行、每行 4–6 字。直白说清"
                      "「是什么+怎么样」或「干什么+什么结果」；禁悬念、反转短语、隐喻、悬空数字。")
    if EVIDENCE_ENABLED:
        board_rule = """【判白板形态，先过三问】把这些项排成五行，观众会不会误以为它们平级？
- list：流程或并列项 → 恰好 5 行，每行 [序号, 2 字主词, ≤12 字副题]。
- diagram：流向/分叉/收窄/占比 → 选形状：
   funnel  {{top:[2], bands:[3], leak:{{label,note}}, side:[{{label,note}},{{label,note}}], footer(≤14字)}}
   split   root, lanes:[{{label,note,end}},{{label,note,end}}], footer
   balance left:{{label,note}}, right:{{label,note}}, footer
   loopline nodes:[≤6个2–4字标签], loop:{{from,to,label}}, footer(≤14字)
   节点 ≤6；靠"其他/等等"凑数、要文字解释才懂的，换形状或改 list。
- evidence：内容是真实界面/作品/数据，要看到实物 → 不需要文字行，交给本地裁块工具。
- image：作者已手动选好截图。
优先用证据：只要视频里出现真实软件界面、作品画廊、数据面板或实操画面，就优先选 evidence，把白板中间从抽象文字换成真实画面；只有内容天然是并列/流程清单、且没有更有说服力的实物画面时才用 list。
判不准就 list；主词必须真的 2 个字。"""
    else:
        board_rule = """【判白板形态，先过三问】把这些项排成五行，观众会不会误以为它们平级？
- 抽帧/证据白板（evidence）已禁用：不要选 evidence，也不要要求抽帧、裁图或证据块。
- diagram（默认优先）：内容有流向/分叉/收窄/层级/占比/闭环/架构关系时，用关系图。
   funnel  {{top:[2], bands:[3], leak:{{label,note}}, side:[{{label,note}},{{label,note}}], footer(≤14字)}}
   split   root, lanes:[{{label,note,end}},{{label,note,end}}], footer
   balance left:{{label,note}}, right:{{label,note}}, footer
   loopline nodes:[≤6个2–4字标签], loop:{{from,to,label}}, footer(≤14字)   # 串行主线 + 回环，适合架构/验收闭环
   节点 ≤6；靠"其他/等等"凑数、要文字解释才懂的，换形状。
- list（仅当内容天然是并列/清单）：恰好 5 行，每行 [序号, 2 字主词, ≤12 字副题]。
- image：作者已手动选好截图。
默认用 diagram 关系图；只有内容真是并列/流程清单才用 list，不要默认并列式；主词必须真的 2 个字。"""

    system = f"""你是 jacob-cover 的内容导演。封面由代码拼装（白板 + 人像 + 两行标题 + 品牌锚点），
背景是手绘风格；你只输出结构，不写画面描述。

{board_rule}

【风格与场景】固定风格 "{style}"（{doc.get('name','')}）。场景只能从这里选：
{', '.join(f"{s['id']}({s['name']}/{s['mood']})" for s in scenes)}。
按内容气质选，不沿用上一条；左上必须留白给标题。

【图标】只能从这些里选，最多 2 个，且视频里必须真的用到：{', '.join(icons) or '无'}。

【硬约束】
- 文字只能来自文稿/字幕，不编数字、工具名、结论。
- header ≤ 16 字，footer ≤ 14 字，副题 ≤ 12 字。
- {title_rule}
- 只返回 JSON。"""

    forced = ""
    if getattr(args, "board_type", None):
        forced = f'\n白板形态已由操作者固定为：{args.board_type}（不必再判断形态，照此输出字段即可）。\n'
    user = f"""视频：{'有' if has_video else '无'}
主题补充：{args.topic or '无'}{forced}
文稿：
{transcript[:12000] or '（无文稿；信息不足时 board.type=list）'}

返回 JSON：
{{
  "title": {{"lines": ["第一行","第二行"], "candidates": [["a1","a2"],["b1","b2"],["c1","c2"]], "subtitle": ""}},
  "board": {{"type": "list|diagram|image", "header": "", "rows": [["01","主词","副题"],…5],
             "shape": "funnel|split|balance|loopline", "content": {{}}, "reason": ""}},
  "scene": "场景id",
  "icons": ["文件名.png"],
  "one_liner": "一句话观点（不上封面）",
  "notes": "为什么这么判"
}}"""
    frame_list = ", ".join(f"{f['label']}@{f['ts']}s" for f in (frames or []))
    if frame_list:
        user += f"""

候选帧已附（按时间顺序）：{frame_list}
先看帧再判形态：如果候选帧里有真实软件界面、结果面板、作品画廊或数据面板，
优先 board.type=diagram（关系图）；若内容纯粹是并列清单再用 list。"""
    if frames:
        content = [{"type": "text", "text": user}]
        for f in frames:
            content.append({"type": "text", "text": f"Frame {f['label']} ts={f['ts']}s"})
            content.append({"type": "image_url",
                            "image_url": {"url": sn_api.data_uri(Path(f["path"]), max_side=768, quality=80)}})
        return [{"role": "system", "content": system}, {"role": "user", "content": content}]
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def run_analysis(args, messages, work):
    if args.dry_run:
        (work / "analysis_request.json").write_text(
            json.dumps(messages, ensure_ascii=False, indent=2), encoding="utf-8")
        print("dry-run：已写请求，不调 API")
        return None
    text = ""
    for attempt in range(2):
        text = sn_api.chat(messages, model=args.analysis_model, temperature=0.2,
                           max_tokens=12000, timeout=args.timeout,
                           response_format={"type": "json_object"})
        if text and text.strip():
            break
        print(f"  分析返回空（第 {attempt + 1} 次），重试…")
    try:
        data = sn_api.extract_json(text)
    except Exception as e:
        (work / "analysis_raw.txt").write_text(text or "", encoding="utf-8")
        raise SystemExit(f"分析输出不是 JSON：{e}；原文见 {work/'analysis_raw.txt'}")
    (work / "analysis.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    return data


def pick_lines(lines):
    lines = [str(x).strip() for x in (lines or []) if str(x).strip()]
    if len(lines) < 2:
        raise SystemExit(f"标题必须两行，收到 {lines}")
    return lines[:2]


def valid_icons(names):
    ok = []
    for n in names or []:
        if (ICONS / n).exists():
            ok.append(n)
        else:
            print(f"  [warn] 图标不存在，忽略：{n}")
    return ok[:2]


def evidence_config(args, analysis, work):
    """跑 board_evidence.py 出三画幅裁块；失败就退回 list? 不，直接报错。"""
    header = (analysis.get("board") or {}).get("header", "")
    images = {}
    for aspect in args.aspects:
        cmd = [sys.executable, str(HERE / "board_evidence.py"), "--video", str(args.video),
               "--aspect", aspect, "--header", header, "--out", str(work / aspect)]
        if getattr(args, "evidence_frame", 0):
            cmd += ["--frame", str(args.evidence_frame)]
        if getattr(args, "evidence_box", ""):
            cmd += ["--box", args.evidence_box]
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            print(out.stdout, out.stderr, file=sys.stderr)
            raise SystemExit(f"证据白板失败（{aspect}）")
        # board_evidence 可能先在 stdout 打日志；取最后一个 JSON 对象
        txt = out.stdout.strip()
        j = txt.rfind("\n{")
        snippet_txt = txt[j+1:] if j >= 0 else txt
        snippet = json.loads(snippet_txt).get("config", {}).get("board", {})
        raw = snippet.get("image")
        mode = getattr(args, "evidence_style", "ai")
        if raw and mode != "off":
            styled = work / aspect / f"evidence_{aspect}_styled.png"
            r2 = subprocess.run([sys.executable, str(HERE / "evidence_style.py"),
                                 "--input", raw, "--style", args.style,
                                 "--mode", mode, "--out", str(styled)],
                                capture_output=True, text=True)
            print("  " + (r2.stdout or r2.stderr).strip().splitlines()[-1])
            if r2.returncode == 0 and styled.exists():
                images[aspect] = str(styled)
            else:
                images[aspect] = raw
                print(f"  [warn] {aspect} 风格统一失败，用原裁块", file=sys.stderr)
        else:
            images[aspect] = raw
        print(f"  evidence {aspect} -> {images[aspect]}")
    return {"type": "evidence", "header": header, "images": images}


def resolve_output_dir(args):
    """相对 output_dir 以视频所属作品目录为准（02_视频文件 → 作品根）；绝对路径原样用。"""
    out = Path(args.output_dir)
    if out.is_absolute():
        return out
    if args.video:
        v = Path(args.video).resolve()
        for p in v.parents:
            if p.name == "02_视频文件":
                return p.parent / out
        return v.parent / out
    return Path.cwd() / out


def build_config(args, analysis, evidence_board=None):
    title = pick_lines(args.title_lines or (analysis.get("title") or {}).get("lines"))
    board = analysis.get("board") or {"type": "list"}
    btype = board.get("type", "list")
    if btype == "evidence":
        if not args.video:
            raise SystemExit("evidence 白板需要 --video")
        board = evidence_board
    elif btype == "image":
        src = args.board_image or board.get("image")
        if not src or not Path(src).exists():
            raise SystemExit("board.type=image 但没有可用截图：传 --board-image")
        board = {"type": "image", "image": str(src), "header": board.get("header", "")[:16]}
    elif btype == "diagram":
        board = {"type": "diagram", "shape": board.get("shape", "funnel"),
                 "header": board.get("header", "")[:16],
                 "content": board.get("content") or {}}
    else:
        rows = (board.get("rows") or [])[:5]
        if len(rows) < 3:
            raise SystemExit(f"list 至少 3 行，收到 {len(rows)} 行")
        board = {"type": "list", "header": board.get("header", "")[:16],
                 "rows": [[str(c)[:12] for c in r[:3]] for r in rows]}
    cfg = {
        "video": str(args.video) if args.video else "",
        "style": args.style,
        "title": title,
        "title_raw": "".join(title),
        "title_source": "author",
        "board": board,
        "scene": analysis.get("scene") or "",
        "icons": valid_icons(analysis.get("icons")),
        "aspects": list(args.aspects),
        "output_dir": str(resolve_output_dir(args)),
    }
    if analysis.get("brand"):
        cfg["brand"] = analysis["brand"]
    return cfg


def ensure_scene_assets(args, cfg):
    """场景缺背景时用 SenseNova 补三画幅；没 key 就回退风格包背景。"""
    scene = cfg.get("scene")
    if not scene:
        return
    style = cfg["style"]
    import importlib.util
    spec = importlib.util.spec_from_file_location("gen_scenes", HERE / "gen_scenes.py")
    gs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gs)
    key = sn_api.api_key()
    for aspect in cfg["aspects"]:
        out = STYLES / style / "scenes" / scene / f"bg-{aspect}.png"
        if out.exists():
            continue
        if args.skip_images or not key:
            print(f"  [warn] {scene}/{aspect} 缺背景，回退风格包背景")
            continue
        ok = gs.gen(style, scene, aspect, key)
        print(f"  背景 {scene}/{aspect}：" + ("已生成" if ok else "失败，回退风格包"))


def render(args, cfg_path):
    r = subprocess.run([sys.executable, str(SKILL / "layout.py"), str(cfg_path)],
                       capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        raise SystemExit(f"layout.py 失败（码 {r.returncode}）")
    c = subprocess.run([sys.executable, str(HERE / "board_check.py"), str(cfg_path), "--verbose"],
                       capture_output=True, text=True)
    print(c.stdout.strip())
    if c.returncode != 0:
        print(c.stderr.strip(), file=sys.stderr)
    return c.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=None)
    ap.add_argument("--subtitle", default=None, help="srt/ass/txt/md 文稿")
    ap.add_argument("--title", default=None, help="作者定稿标题，两行用 | 分隔")
    ap.add_argument("--topic", default="")
    ap.add_argument("--style", default="ghibli")
    ap.add_argument("--board-image", default=None)
    ap.add_argument("--board-type", default=None, choices=["list", "diagram", "evidence", "image"],
                    help="强制白板形态（evidence 需要 state.json 未禁用）")
    ap.add_argument("--evidence-frame", type=int, default=0, help="证据白板：手动指定候选帧序号（1 起）")
    ap.add_argument("--evidence-style", default="ai", choices=["ai", "local", "off"],
                    help="证据块风格统一：local=本地暖调+纸纹+墨边（默认，文字 100%% 保真）；ai=U1 风格迁移；off=原样")
    ap.add_argument("--evidence-box", default="", help='证据白板：手动裁框 "x,y,w,h"（归一化）')
    ap.add_argument("--aspects", default="4x3,3x4,16x9")
    ap.add_argument("--output-dir", default="03_封面文件")
    ap.add_argument("--config-out", default=str(SKILL / "config.json"))
    ap.add_argument("--analysis-model", default=sn_api.CHAT_MODEL)
    ap.add_argument("--analysis-json", default=None, help="离线测试：直接读分析结果")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-images", action="store_true")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()

    a.aspects = tuple(x.strip() for x in a.aspects.split(",") if x.strip() in ASPECTS)
    if not a.aspects:
        raise SystemExit(f"--aspects 只能是 {ASPECTS} 的组合")
    a.title_lines = [x.strip() for x in a.title.split("|") if x.strip()] if a.title else []
    # 模型分工守卫：分析/多模态必须是对模型，生图必须是图像模型；选错立刻报错。
    sn_api.ensure_chat_model(a.analysis_model)
    sn_api.ensure_image_model(sn_api.IMAGE_MODEL)
    if not a.video and not a.subtitle and not a.board_image:
        raise SystemExit("至少给 --video / --subtitle / --board-image 之一")
    if a.board_type == "evidence" and not EVIDENCE_ENABLED:
        raise SystemExit("抽帧/证据白板已关闭（state.json evidence_enabled=false）；改回 true 或改用 --board-type diagram / list。")

    stem = (Path(a.video).stem if a.video else
            Path(a.board_image).stem if a.board_image else
            Path(a.subtitle).stem if a.subtitle and Path(a.subtitle).stem not in ("", "null") else
            "cover")
    work = SKILL / "state" / f"{stem}.script"
    work.mkdir(parents=True, exist_ok=True)
    print(f"脚本模式：{stem} · 分析 {a.analysis_model} · 生图 {sn_api.IMAGE_MODEL}")

    transcript = read_transcript(a.subtitle)[:20000] if a.subtitle else ""

    if a.analysis_json:
        analysis = json.loads(Path(a.analysis_json).read_text())
        (work / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
        print(f"  离线分析：{a.analysis_json}")
    else:
        frames = sample_frames(a.video, work) if (a.video and EVIDENCE_ENABLED) else []
        if frames:
            print(f"  分析附带 {len(frames)} 张候选帧")
        msgs = build_messages(a, transcript, a.style, scene_list(a.style),
                              icon_list(), bool(a.video), frames=frames)
        analysis = run_analysis(a, msgs, work)
        if analysis is None:
            return 0

    if a.board_type:
        analysis.setdefault("board", {})["type"] = a.board_type
        if a.board_type == "evidence" and not (analysis.get("board") or {}).get("header"):
            analysis["board"]["header"] = ""
    if (analysis.get("board") or {}).get("type") == "evidence" and not EVIDENCE_ENABLED:
        raise SystemExit("分析返回了 evidence，但 state.json evidence_enabled=false；改回 true 或改用 diagram / list。")

    if not a.title_lines:
        print("标题未定稿，候选：")
        cands = None
        try:
            cmd = [sys.executable, str(HERE / "title_draft.py"), "--json"]
            if a.subtitle:
                cmd += ["--text", a.subtitle]
            elif a.topic:
                cmd += ["--topic", a.topic]
            else:
                cmd = None
            if cmd:
                r = subprocess.run(cmd, capture_output=True, text=True)
                if r.returncode == 0:
                    cands = json.loads(r.stdout).get("candidates")
        except Exception as e:
            print(f"  [warn] title_draft 失败：{e}")
        if not cands:
            cands = [{"type": "?", "lines": c} for c in
                     ((analysis.get("title") or {}).get("candidates") or [])]
        for i, c in enumerate(cands[:3], 1):
            lines = c.get("lines") or []
            print(f"  {i}. [{c.get('type','?')}] {' / '.join(lines)}  —— {c.get('why','')}")
        print('确认后加 --title "第一行|第二行" 再跑；本次不落 config。')
        return 3

    evidence_board = None
    if (analysis.get("board") or {}).get("type") == "evidence" and EVIDENCE_ENABLED:
        evidence_board = evidence_config(a, analysis, work)

    cfg = build_config(a, analysis, evidence_board)
    cfg_path = Path(a.config_out)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    print(f"  已写 config：{cfg_path}")

    ensure_scene_assets(a, cfg)
    if a.no_render:
        print("--no-render：只写 config")
        return 0
    code = render(a, cfg_path)
    print(json.dumps({"config": str(cfg_path), "analysis": str(work / "analysis.json"),
                      "board_check": "PASS" if code == 0 else "FAIL"}, ensure_ascii=False))
    return 0 if code == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
