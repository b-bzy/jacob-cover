#!/usr/bin/env python3
"""SenseNova 调用小工具：读 key、发对话、发多模态。

key 只从 SENSITIME_API_KEY 环境变量或 ~/.dsh/.credentials.yaml 读，不落盘、不回显。
"""
import base64, io, json, os, urllib.request
from pathlib import Path

API = "https://token.sensetime.com/api/v1"
CHAT_MODEL = os.environ.get("SN_CHAT_MODEL", "deepseek-v4.1-flash")
IMAGE_MODEL = os.environ.get("SN_MODEL", "sensenova-u1-pro")


def api_key():
    key = os.environ.get("SENSITIME_API_KEY") or os.environ.get("SENSENOVA_API_KEY")
    if key:
        return key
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
