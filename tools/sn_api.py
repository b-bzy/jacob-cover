#!/usr/bin/env python3
"""SenseNova 调用小工具：读 key、发对话、发多模态。

key 只从 SENSITIME_API_KEY 环境变量或 ~/.dsh/.credentials.yaml 读，不落盘、不回显。
"""
import base64, io, json, os, urllib.request
from pathlib import Path

API = "https://token.sensetime.com/api/v1"
CHAT_MODEL = os.environ.get("SN_CHAT_MODEL", "deepseek-v4.1-flash")
IMAGE_MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")

# 模型分工是硬约束：这张表来自网关 GET /models 的 mode 字段（缺省 = 对话）。
# 生图模型只能走 /images/generations 和 /images/edits；拿它当 chat 模型用，
# chat 接口会直接回 400「模型未找到」。守卫选错就立刻报错，不让它静默跑到超时。
IMAGE_ONLY_MODELS = {"sensenova-u1-pro", "sensenova-u1.5-lite", "sensenova-u1.6-lite"}
NON_CHAT_MODES = {"image", "embedding", "rerank", "tts", "stt"}
_MODES = None  # 缓存：{model_id: mode}，None = 还没拉过


def model_modes(use_cache=True):
    """网关 GET /models 的 id→mode 表。取不到返回 {}（守卫退回本地已知表）。"""
    global _MODES
    if use_cache and _MODES is not None:
        return _MODES
    try:
        key = api_key()
        if not key:
            _MODES = {}
            return _MODES
        req = urllib.request.Request(f"{API}/models",
                                     headers={"Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.load(r)
        out = {}
        for m in data.get("data", []):
            mid = m.get("id")
            if mid:
                out[mid] = m.get("mode") or "chat"
        _MODES = out
    except Exception:
        _MODES = {}
    return _MODES


def model_mode(model):
    """模型能力：'image' / 'embedding' / ...；对话模型返回 'chat'；未知返回 None。"""
    modes = model_modes()
    if model in modes:
        return modes[model]
    if model in IMAGE_ONLY_MODELS:
        return "image"
    return None


def ensure_chat_model(model):
    """对话/多模态接口的守卫：拒绝把生图等非对话模型当聊天模型用。"""
    mode = model_mode(model)
    if mode in NON_CHAT_MODES:
        raise RuntimeError(
            f"模型 {model} 是 {mode} 模型，不能当对话/多模态模型用（chat/completions 会报"
            f"「模型未找到」）。对话请用 {CHAT_MODEL}；出图请走 /images/generations 或 "
            f"/images/edits（tools/gen_images.py、tools/gen_scenes.py）。")
    return mode


def ensure_image_model(model):
    """生图接口的守卫：只接受图像模型（或能力未知的自备后端端点）。"""
    mode = model_mode(model)
    if mode is not None and mode != "image":
        raise RuntimeError(
            f"模型 {model} 是 {mode} 模型，不能用于生图接口；生图请用 {IMAGE_MODEL}。")
    return mode


def api_key():
    key = os.environ.get("SENSITIME_API_KEY") or os.environ.get("SENSENOVA_API_KEY")
    if key:
        return key
    import json
    local = Path.home() / ".config" / "jacob-cover" / "keys.json"
    if local.exists():
        try:
            doc = json.loads(local.read_text(encoding="utf-8"))
        except Exception:
            doc = {}
        for n in ("SENSITIME_API_KEY", "SENSENOVA_API_KEY", "sensitime_api_key", "sensenova_api_key"):
            if doc.get(n):
                return str(doc[n]).strip()
    p = Path.home() / ".dsh" / ".credentials.yaml"
    if p.exists():
        try:
            import yaml
            data = yaml.safe_load(p.read_text()) or {}
        except Exception:
            return ""
        names = {"sensitime_api_key", "sensenova_api_key"}

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if isinstance(v, str) and k.lower() in names:
                        return v
                    r = walk(v)
                    if r:
                        return r
            elif isinstance(o, list):
                for v in o:
                    r = walk(v)
                    if r:
                        return r
            return ""
        return walk(data)
    return ""


def data_uri(path, max_side=1024, quality=85):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def chat(messages, *, model=CHAT_MODEL, temperature=0.2, timeout=120, max_tokens=2000, response_format=None):
    ensure_chat_model(model)
    key = api_key()
    if not key:
        raise RuntimeError("缺少 SENSITIME_API_KEY（环境变量或 ~/.dsh/.credentials.yaml）")
    payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if response_format:
        payload["response_format"] = response_format
    req = urllib.request.Request(
        f"{API}/chat/completions", data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)
    return out["choices"][0]["message"].get("content") or ""


def chat_text(prompt, system="", **kw):
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    return chat(msgs, **kw)


def chat_vision(prompt, images, **kw):
    content = [{"type": "text", "text": prompt}]
    for p in images:
        content.append({"type": "image_url", "image_url": {"url": data_uri(p)}})
    return chat([{"role": "user", "content": content}], **kw)


def extract_json(text):
    """从模型输出里抠第一个完整 JSON 对象。"""
    start = text.find("{")
    if start < 0:
        raise ValueError("模型没有返回 JSON")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("JSON 不完整")
