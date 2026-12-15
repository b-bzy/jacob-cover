#!/usr/bin/env python3
"""jacob-cover 启动体检（Ask-gate 的机器部分）。

只做检查和记录，不提问、不生图、不改封面。提问由 Agent 用宿主的
ask_user_question 工具发起，问完用 `record` 子命令落一行状态。

用法：
  python3 tools/preflight.py --style ghibli                 # 体检（人可读）
  python3 tools/preflight.py --style ghibli --json          # 体检（机器读）
  python3 tools/preflight.py record --video <路径> --ip <路径|keep|none> \
      --backend <标签> [--api-base ...] [--model ...] [--key-env ...]

退出码：0=全部就绪；3=有必修项未解决（脚本会列出 pending）。
"""
import argparse, json, os, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STATE = SKILL / "state.json"
CONFIG = SKILL / "config.json"
ROOT = SKILL.parent.parent           # 仓库根（inputs 相对这里）
CLIPS = ("mp4", "mov", "m4v", "mkv", "avi", "webm")

KEY_ENVS = ["SENSITIME_API_KEY", "SENSENOVA_API_KEY", "ZENMUX_API_KEY",
            "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
            "DASHSCOPE_API_KEY", "ARK_API_KEY", "FAL_KEY",
            "REPLICATE_API_TOKEN", "VOLC_ACCESSKEY", "MINIMAX_API_KEY"]
KEY_FILES = [Path.home() / ".oil-cover/config.json",
             Path.home() / ".config/jacob-cover/keys.json",
             Path.home() / ".jacob-cover.json"]
PORTRAIT_CANDIDATES = ["**/02_人像与抠图/原始照片.jpg", "**/02_人像与抠图/人像-透明.png",
                       "**/*人像*透明*.png", "**/*原始照片*.jpg"]

def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            return {}
    return {}

def default_video():
    """优先上次确认的片子，其次 config.json。"""
    st = load_state()
    lv = (st.get("last_video") or {}).get("path")
    if lv:
        return lv
    if not CONFIG.exists():
        return None
    try:
        return json.loads(CONFIG.read_text()).get("video")
    except Exception:
        return None

def video_candidates(path):
    """配置的视频不存在时，给同项目目录下能用的素材候选。"""
    out = []
    if not path:
        return out
    p = Path(path)
    d = (ROOT / p).parent if not p.is_absolute() else p.parent
    for sub in [d / "02_视频文件", d, d / "05_过程素材", d / "06_归档", ROOT / "作品"]:
        if not sub.is_dir():
            continue
        for f in sorted(sub.glob("*")):
            if f.is_file() and f.suffix.lower().lstrip(".") in CLIPS:
                out.append({"path": str(f), "size_mb": round(f.stat().st_size / 1e6, 1)})
        if out:
            break
    # 同项目最近改动的成片，最多 5 个
    if not out and d.is_dir():
        for f in sorted(d.rglob("*")):
            if f.is_file() and f.suffix.lower().lstrip(".") in CLIPS:
                out.append({"path": str(f), "size_mb": round(f.stat().st_size / 1e6, 1)})
    return out[:6]


def companion_files(path):
    """顺带看一眼稿件/视频目录，帮 Agent 把问题问准。"""
    if not path:
        return {}
    p = Path(path)
    d = (ROOT / p).parent if not p.is_absolute() else p.parent
    vdir = d / "02_视频文件"
    sdir = d / "01_稿件"
    return {
        "project_dir": str(d),
        "video_dir": str(vdir) if vdir.exists() else None,
        "video_dir_count": len([f for f in vdir.glob("*") if f.is_file()]) if vdir.exists() else 0,
        "script_dir": str(sdir) if sdir.exists() else None,
        "scripts": [f.name for f in sdir.glob("*")
                    if f.suffix.lower() in (".md", ".txt", ".srt", ".docx")][:6] if sdir.exists() else [],
    }


def probe_video(p):
    """返回 (exists, 详情字符串)。有 ffprobe 就报时长/分辨率。"""
    if not p:
        return False, "未指定"
    path = Path(p)
    if not path.is_absolute():
        path = (ROOT / path)
    if not path.exists():
        # 尝试在仓库内找同名文件
        hits = list(ROOT.glob(f"**/{Path(p).name}"))
        hint = f"；仓库内有同名文件 {hits[0]}" if hits else ""
        return False, f"找不到 {p}{hint}"
    size = path.stat().st_size / 1e6
    detail = f"{size:.1f} MB"
    if shutil.which("ffprobe"):
        try:
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                 "-of", "json", str(path)],
                capture_output=True, text=True, timeout=20).stdout
            d = json.loads(out)
            st = (d.get("streams") or [{}])[0]
            dur = float((d.get("format") or {}).get("duration") or 0)
            detail = (f"{st.get('width')}×{st.get('height')} · "
                      f"{st.get('r_frame_rate','?')}fps · {dur/60:.2f} 分钟 · {size:.1f} MB")
        except Exception:
            pass
    return True, detail

def scan_portraits(style):
    """IP 人像：当前风格包的人像 + 仓库里可复用的原始素材。"""
    cur = SKILL / "styles" / style / "portrait.png"
    packs = sorted(p.parent.name for p in (SKILL / "styles").glob("*/portrait.png"))
    sources = []
    for pat in PORTRAIT_CANDIDATES:
        for f in ROOT.glob(pat):
            if f.is_file() and str(f) not in sources:
                sources.append(str(f))
    return {"current": str(cur) if cur.exists() else None,
            "packs_with_portrait": packs, "source_candidates": sources[:5]}

def scan_styles():
    """内置风格包清单：给第二波提问当选项用。"""
    out = []
    for d in sorted((SKILL / "styles").glob("*/style.json")):
        try:
            doc = json.loads(d.read_text())
        except Exception:
            doc = {}
        out.append({"pack": d.parent.name,
                    "name": doc.get("name", d.parent.name),
                    "positioning": doc.get("positioning", ""),
                    "font": doc.get("font", ""),
                    "best_for": doc.get("best_for", []),
                    "has_portrait": (d.parent / "portrait.png").exists(),
                    "sample": str(d.parent / "sample.png")
                    if (d.parent / "sample.png").exists() else None})
    return out


def scan_backends():
    """生图后端：环境变量 / key 文件 / 本机 Codex 配置。只看有没有，不打印 key。"""
    found = []
    for name in KEY_ENVS:
        if os.environ.get(name):
            found.append({"kind": "env", "label": name, "usable": True,
                          "detail": "环境变量已设置（值不读取、不落盘）"})
    for f in KEY_FILES:
        if f.exists():
            found.append({"kind": "keyfile", "label": str(f), "usable": True,
                          "detail": "存在 key 配置文件"})
    # DSH 凭据库：只认条目名，不读值、不回显
    cred = Path.home() / ".dsh/.credentials.yaml"
    if cred.exists():
        try:
            names = [ln.split(":", 1)[0].strip() for ln in cred.read_text().splitlines()
                     if any(ln.strip().startswith(k + ":") for k in KEY_ENVS)]
        except Exception:
            names = []
        if names:
            found.append({"kind": "keyfile", "label": "~/.dsh/.credentials.yaml",
                          "usable": True, "detail": "凭据库里有：" + "、".join(names)})
    # 本机 Codex 配置：有生图模型才算可用
    codex_toml = Path.home() / ".codex/config.toml"
    catalog = Path.home() / ".codex/cc-switch-model-catalog.json"
    if codex_toml.exists():
        detail = "检测到 ~/.codex/config.toml"
        usable = False
        if catalog.exists():
            ids = set(re.findall(r'"id"\s*:\s*"([^"]+)"', catalog.read_text()))
            img = [i for i in ids if re.search(r"image|img|dall|flux|seedream|banana", i, re.I)]
            if img:
                usable = True
                detail += f"，含生图模型：{', '.join(img[:3])}"
            else:
                detail += f"，模型目录里没有生图模型（共 {len(ids)} 个，都是对话模型）"
        else:
            detail += "，但没有模型目录可判断"
        found.append({"kind": "codex", "label": "Codex 配置", "usable": usable,
                      "detail": detail})
    return found

def check(style, video):
    st = load_state()
    v_ok, v_detail = probe_video(video or default_video())
    port = scan_portraits(style)
    back = scan_backends()
    onboarded = bool(st.get("onboarded_at"))
    pending_all = []
    pending = []
    if not v_ok:
        pending.append({"item": "video", "why": "每次必查：字幕/文稿/取帧都来自这个文件"})
    if not onboarded:
        if not port["current"]:
            pending.append({"item": "portrait", "why": "首次：风格包里没有可用人像"})
        if not any(b["usable"] for b in back):
            pending.append({"item": "image_backend", "why": "首次：没有任何可用生图后端"})
    vpath = video or default_video()
    report = {
        "style": style,
        "video": {"path": vpath, "exists": v_ok, "detail": v_detail,
                  "candidates": [] if v_ok else video_candidates(vpath),
                  "companions": companion_files(vpath)},
        "portrait": port,
        "image_backends": back,
        "mode": (st.get("mode") or {}).get("value"),
        "state": {"onboarded_at": st.get("onboarded_at"),
                  "mode": (st.get("mode") or {}).get("value"),
                  "ip_portrait": st.get("ip_portrait"),
                  "image_backend": st.get("image_backend")},
        # 每次都要问的 + 首次要确认的，即使"检测到"也要人点头
        "styles": scan_styles(),
        "last_title": st.get("last_title"),
        "last_style": st.get("last_style"),
        "ask_always": ["video", "title", "style"],
        "ask_first_run": (["mode"] if not st.get("mode") else [])
                        + ([] if onboarded else ["portrait", "image_backend"]),
        "pending": pending,
        "ready": not pending,
    }
    return report

def human(r):
    L = []
    L.append(f"风格包 {r['style']}")
    v = r["video"]
    L.append(f"  {'✅' if v['exists'] else '❌'} 视频  {v['path']}  —  {v['detail']}")
    c = v.get("companions") or {}
    if not v["exists"] and c:
        L.append(f"     项目目录 {c.get('project_dir')}：02_视频文件 有 {c.get('video_dir_count')} 个文件")
        for x in v.get("candidates") or []:
            L.append(f"     候选 {x['path']}（{x['size_mb']} MB）")
        if c.get("scripts"):
            L.append(f"     01_稿件：{', '.join(c['scripts'])}")
    p = r["portrait"]
    L.append(f"  {'✅' if p['current'] else '❌'} 人像  {p['current'] or '（本风格包没有 portrait.png）'}")
    if p["packs_with_portrait"]:
        L.append(f"     其他已有：{', '.join(p['packs_with_portrait'])}")
    if p["source_candidates"]:
        L.append(f"     可复用素材：{p['source_candidates'][0]}")
    L.append("  生图后端：")
    if not r["image_backends"]:
        L.append("     ❌ 没找到任何可用后端")
    for b in r["image_backends"]:
        L.append(f"     {'✅' if b['usable'] else '⚪️'} [{b['kind']}] {b['label']} — {b['detail']}")
    L.append(f"  执行模式：{r.get('mode') or '未设定（首次问一次，默认脚本模式）'}")
    s = r["state"]
    L.append(f"  首次引导：{'已完成 ' + str(s['onboarded_at']) if s.get('onboarded_at') else '未完成（这次要问人像 + 生图模型）'}")
    if s.get("ip_portrait"):
        ip = s["ip_portrait"]
        L.append(f"     人像记录：{ip.get('path') or ip.get('note') or ip.get('mode')}")
    if s.get("image_backend"):
        L.append(f"     后端记录：{s['image_backend'].get('label')}")
    L.append("")
    if r["pending"]:
        L.append("需要问人：")
        for x in r["pending"]:
            L.append(f"  · {x['item']} — {x['why']}")
    else:
        L.append("体检通过；仍要问一句视频确认（每次必问）。")
    return "\n".join(L)

def record(args):
    st = load_state()
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    if args.mode:
        st["mode"] = {"value": args.mode, "declared_at": now}
    if args.video:
        if args.video == "none":
            st["last_video"] = {"path": None, "confirmed_at": now, "exists": False,
                                "note": "本次声明只做风格实验，不锁视频"}
        else:
            p = Path(args.video)
            abs_p = p if p.is_absolute() else (ROOT / p)
            st["last_video"] = {"path": str(abs_p), "confirmed_at": now,
                                "exists": abs_p.exists()}
    if args.ip == "keep":
        st["ip_portrait"] = {"mode": "reuse_existing", "declared_at": now,
                             "note": "复用现有风格包的人像，不换照片"}
    elif args.ip:
        if args.ip == "none":
            st["ip_portrait"] = {"path": None, "declared_at": now,
                                  "note": "用户选择没有 IP 形象，走无人物版"}
        else:
            p = Path(args.ip)
            abs_p = p if p.is_absolute() else (ROOT / p)
            st["ip_portrait"] = {"path": str(abs_p), "declared_at": now,
                                 "exists": abs_p.exists()}
    if args.title:
        lines = [x.strip() for x in args.title.split("|") if x.strip()]
        st["last_title"] = {"lines": lines,
                            "source": args.title_source or "author",
                            "declared_at": now}
        if any(len(x) > 12 for x in lines):
            print(f"[warn] 有标题行超过 12 字，字号会被压小：{lines}")
    if args.style_pack:
        pack = SKILL / "styles" / args.style
        if not (pack / "portrait.png").exists() and not (pack / "bg-4x3.png").exists():
            print(f"[warn] styles/{args.style_pack} 不存在，风格没记录")
        else:
            st["last_style"] = {"pack": args.style, "declared_at": now}
    if args.backend:
        if args.model:
            sys.path.insert(0, str(HERE))
            import sn_api
            mode = sn_api.model_mode(args.model)
            if mode is not None and mode != "image":
                raise SystemExit(
                    f"{args.model} 是 {mode} 模型，不能记为生图后端；生图请用 "
                    f"{sn_api.IMAGE_MODEL}（sensenova-u1-pro）。")
        st["image_backend"] = {"label": args.backend, "api_base": args.api_base,
                               "model": args.model, "key_env": args.key_env,
                               "declared_at": now}
        st.setdefault("onboarded_at", now)
    if not st.get("onboarded_at") and st.get("ip_portrait") and st.get("image_backend"):
        st["onboarded_at"] = now
    # 同步进 config.json，layout.py 才能直接跑
    if not args.no_config and (args.style_pack or args.title or args.video):
        cfg = {}
        if CONFIG.exists():
            try:
                cfg = json.loads(CONFIG.read_text())
            except Exception:
                cfg = {}
        v = (st.get("last_video") or {}).get("path")
        if v and (st["last_video"] or {}).get("exists"):
            cfg["video"] = v
        if st.get("last_style"):
            cfg["style"] = st["last_style"]["pack"]
        if st.get("last_title"):
            cfg["title"] = st["last_title"]["lines"]
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
        print(f"已同步 config.json（style={cfg.get('style')} / title={cfg.get('title')}）")
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n")
    print(f"已记录 -> {STATE}")
    print(json.dumps(st, ensure_ascii=False, indent=2))
    return 0

def main():
    ap = argparse.ArgumentParser()
    # 不带子命令 = check（skill 里直接 `preflight.py --style x --video y`）
    ap.add_argument("--style", default="ghibli")
    ap.add_argument("--video", default=None)
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check")
    c.add_argument("--style", default="ghibli")
    c.add_argument("--video", default=None)
    c.add_argument("--json", action="store_true")
    r = sub.add_parser("record")
    r.add_argument("--style", dest="style_pack", default=None, help="风格包名")
    r.add_argument("--mode", default=None, choices=["script", "agent-native"], help="执行模式")
    r.add_argument("--video", default=None)
    r.add_argument("--ip", default=None, help="人像路径，或 keep / none")
    r.add_argument("--backend", default=None, help="后端标签，如 sensenova / codex / 自备API")
    r.add_argument("--api-base", default=None)
    r.add_argument("--model", default=None)
    r.add_argument("--key-env", default=None, help="只记环境变量名，不记 key 明文")
    r.add_argument("--title", default=None, help="两行用 | 分隔，逐字锁定")
    r.add_argument("--title-source", default=None, choices=["author", "draft"])
    r.add_argument("--no-config", action="store_true", help="只记 state，不改 config.json")
    args = ap.parse_args()

    if args.cmd == "record":
        return record(args)
    style = getattr(args, "style", None) or "ghibli"
    video = getattr(args, "video", None)
    report = check(style, video)
    if getattr(args, "json", False):
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(human(report))
    return 0 if report["ready"] else 3

if __name__ == "__main__":
    sys.exit(main())
