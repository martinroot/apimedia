#!/usr/bin/env python3
"""OpenRouter generation adapter for the ApiMedia admin API.

Only standard library is used. All network calls are server-side; the key is
never exposed to the browser.
"""
import base64
import binascii
import hashlib
import json
import os
import re
import uuid
from urllib.parse import urlparse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

OR_BASE = "https://openrouter.ai/api/v1"
MEDIA_ROOT = "/var/www/neuralbox-catalog/media"
GEN_DIR = os.path.join(MEDIA_ROOT, "generated")
SRC_DIR = os.path.join(GEN_DIR, "sources")
PUBLIC_PREFIX = "/media/generated/"

# Только модели с реальным 1-в-1 аналогом в каталоге OpenRouter.
# Замены, дефолты и «похожие» модели сюда НЕ попадают: если аналога нет,
# генерация блокируется и модель помечается как неподдерживаемая.
MODEL_MAP = {
    "bytedance/seedance-2-5": ("bytedance/seedance-2.5", "video", "exact"),
    "bytedance/seedance-2-5-flash": ("bytedance/seedance-2.5-flash", "video", "exact"),
    "bytedance/seedance-2": ("bytedance/seedance-2.0", "video", "exact"),
    "nano-banana-pro": ("google/gemini-3-pro-image", "image", "exact"),
    "nano-banana-2-1": ("google/gemini-nano-banana-2.1", "image", "exact"),
    "nano-banana-2": ("google/gemini-3.1-flash-image", "image", "exact"),
    "nano-banana-2-lite": ("google/gemini-3.1-flash-lite-image", "image", "exact"),
    "google/nano-banana": ("google/gemini-2.5-flash-image", "image", "exact"),
    "gpt-image-2-text-to-image": ("openai/gpt-image-2", "image", "exact"),
    "gpt-image-2-image-to-image": ("openai/gpt-image-2", "image", "exact"),
    "gpt-image-2-5-flare-image-to-image": ("openai/gpt-image-2.5-flare", "image", "exact"),
    "gpt-image-2-5-flare-text-to-image": ("openai/gpt-image-2.5-flare", "image", "exact"),
    "openai/gpt-image-2.6-flare": ("openai/gpt-image-2.6-flare", "image", "exact"),
    "wan/3-0-video": ("alibaba/wan-3.0", "video", "exact"),
    "wan/3-0-video-prime": ("alibaba/wan-3.0-prime", "video", "exact"),
    "seedream/5-pro-image-to-image": ("bytedance-seed/seedream-5-0-pro", "image", "exact"),
    "seedream/4.5-edit": ("bytedance-seed/seedream-4.5", "image", "exact"),
    "seedream/4.5-text-to-image": ("bytedance-seed/seedream-4.5", "image", "exact"),
    "grok-imagine-video-1-5-preview": ("x-ai/grok-imagine-video-1.5", "video", "exact"),
    "eleven_v4": ("elevenlabs/eleven-v4", "speech", "exact"),
    "eleven_v3": ("elevenlabs/eleven-v3", "speech", "exact"),
    "hailuo-3": ("minimax/hailuo-3", "video", "exact"),
    "meta/muse-image": ("meta/muse-image", "image", "exact"),
}

# Модели каталога, для которых 1-в-1 аналога в OpenRouter нет.
UNSUPPORTED_MODELS = {
    "apimedia": "Внутренняя модель каталога без 1-в-1 аналога в OpenRouter",
    "higgsfield-genjutsu": "Higgsfield в OpenRouter отсутствует",
    "midjourney": "Midjourney в OpenRouter отсутствует",
    "V6": "Midjourney V6 в OpenRouter отсутствует",
    "V5_5": "Midjourney V5.5 в OpenRouter отсутствует",
    "neuralbox/motion-control-pro": "Нет 1-в-1 аналога (предлагался Seedance — замена)",
    "edit/face-swap": "Нет 1-в-1 аналога (предлагалась замена)",
    "seedance/v1-pro-fast": "Seedance v1 Pro Fast отсутствует в OpenRouter",
    "gpt-image/1.5-image-to-image": "GPT Image 1.5 отсутствует в OpenRouter",
    "4o-image-api": "Точное соответствие 4o-image-api не подтверждено",
    "google/nano-banana-edit": "Отдельной модели Nano Banana Edit в OpenRouter нет",
    "grok-imagine/image-to-image": "Версия Grok Imagine Image не совпадает с каталогом",
    "grok-imagine/text-to-video": "Версия Grok Imagine Video не совпадает с каталогом",
    "grok-imagine/image-to-video": "Версия Grok Imagine Video не совпадает с каталогом",
    "veo3_lite": "Veo 3 Lite не совпадает с Veo 3.1 Lite в OpenRouter",
    "hailuo/02-image-to-video-pro": "Hailuo 02 Pro отсутствует, доступен только 2.3",
    "kling/ai-avatar-standard": "Kling/HeyGen — разные вендоры, это замена",
    "lockstep": "Модель Lockstep в OpenRouter отсутствует",
}
for _model in (
    "kling-omni", "kling-3.0/motion-control", "kling-3.0/video",
    "kling-2.6/text-to-video", "kling-4.0/video",
):
    UNSUPPORTED_MODELS[_model] = "Kling в OpenRouter отсутствует"

DEFAULT_TARGET = {}

ASPECTS = [
    ("16:9", 16 / 9), ("9:16", 9 / 16), ("1:1", 1.0),
    ("4:3", 4 / 3), ("3:4", 3 / 4), ("3:2", 3 / 2),
    ("2:3", 2 / 3), ("4:1", 4.0), ("1:4", 0.25),
]
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".avi", ".m4v"}
AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp"}
SAFE_EXT = IMAGE_EXTS | VIDEO_EXTS | AUDIO_EXTS | {".bin"}


def ensure_dirs():
    os.makedirs(GEN_DIR, exist_ok=True)
    os.makedirs(SRC_DIR, exist_ok=True)


def aspect_ratio(value):
    """Normalize a catalog aspect (often a float) to an OpenRouter string."""
    if value is None or value == "":
        return "16:9"
    text = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?\s*:\s*\d+(\.\d+)?", text):
        a, b = text.split(":")
        try:
            return "%g:%g" % (float(a), float(b))
        except ValueError:
            return "16:9"
    try:
        num = float(text)
    except ValueError:
        return "16:9"
    if num <= 0:
        return "16:9"
    return min(ASPECTS, key=lambda item: abs(item[1] - num))[0]


_LIVE_IDS = {"ids": None, "ts": 0.0}


def live_target_ids(force=False):
    """Actual OpenRouter model IDs; fail closed if the catalogue cannot be fetched."""
    import time
    now = time.time()
    if (not force and _LIVE_IDS["ids"] is not None
            and now - _LIVE_IDS["ts"] < 900):
        return _LIVE_IDS["ids"]
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        for path in ("/etc/apimedia-or.env", os.path.join(
                os.path.dirname(os.path.abspath(__file__)), ".env")):
            try:
                with open(path, encoding="utf-8", errors="ignore") as env_file:
                    for line in env_file:
                        if line.startswith("OPENROUTER_API_KEY="):
                            key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
            except OSError:
                pass
            if key:
                break
    ids = set()
    if key:
        try:
            request = Request("https://openrouter.ai/api/v1/models",
                              headers={"Authorization": "Bearer " + key})
            with urlopen(request, timeout=12) as response:
                ids = {str(item.get("id", "")) for item in json.loads(
                    response.read().decode("utf-8")).get("data", []) if item.get("id")}
        except Exception as exc:
            print("live models lookup failed: %s" % type(exc).__name__)
    _LIVE_IDS["ids"] = ids
    _LIVE_IDS["ts"] = now
    return ids


def route(model, media_type=None):
    """Return the OpenRouter target only for a real, currently available 1:1 match."""
    key = str(model or "").strip()
    entry = MODEL_MAP.get(key)
    if entry:
        target, flow, note = entry
        if target not in live_target_ids():
            reason = "Модель %s отсутствует в текущем списке OpenRouter" % target
            return {"target": None, "flow": flow, "note": "unsupported",
                    "model": key, "supported": False, "reason": reason}
        return {"target": target, "flow": flow, "note": note, "model": key,
                "supported": True, "reason": ""}
    flow = "video" if media_type == "video" else (
        "speech" if media_type in ("voice", "music") else "image")
    reason = UNSUPPORTED_MODELS.get(
        key, "Модель %s не найдена в списке 1-в-1 аналогов OpenRouter" % (key or "без названия"))
    return {"target": None, "flow": flow, "note": "unsupported", "model": key,
            "supported": False, "reason": reason}


def safe_name(name):
    name = os.path.basename(str(name or ""))
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name[:120] or "file"


def ext_for(content_type, url="", default=".png"):
    ct = str(content_type or "").split(";", 1)[0].strip().lower()
    mapping = {
        "image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg",
        "image/webp": ".webp", "image/gif": ".gif", "image/svg+xml": ".svg",
        "video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm",
        "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav",
        "audio/ogg": ".ogg", "audio/mp4": ".m4a",
    }
    if ct in mapping:
        return mapping[ct]
    path_ext = os.path.splitext(urlparse(str(url or "")).path)[1].lower()
    if path_ext in SAFE_EXT:
        return path_ext
    return default


def kind_for(ext):
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    return "image"


def public_for(path):
    return PUBLIC_PREFIX + os.path.relpath(path, GEN_DIR).replace(os.sep, "/")


def is_safe_url(url):
    if not isinstance(url, str) or not url:
        return False
    if url.startswith("data:"):
        return True
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1") or host.startswith(("10.", "192.168.", "172.")):
        return False
    return True


def fetch_bytes(url, max_bytes=32 * 1024 * 1024):
    """Fetch a source/result URL. Accepts http(s) and base64 data URLs."""
    if not is_safe_url(url):
        raise ValueError("Недопустимый URL источника")
    if url.startswith("data:"):
        head, _, encoded = url.partition(",")
        if not encoded:
            raise ValueError("Пустой data URL")
        try:
            data = base64.b64decode(encoded)
        except (binascii.Error, ValueError):
            raise ValueError("Некорректный data URL")
        content_type = head[5:].split(";", 1)[0] or "application/octet-stream"
    else:
        req = Request(url, headers={"User-Agent": "ApiMediaAdmin/1.0"})
        with urlopen(req, timeout=45) as response:
            content_type = response.headers.get("Content-Type", "")
            data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Файл слишком большой (лимит 32 МБ)")
    return data, content_type


def write_atomic(path, data):
    tmp = path + ".tmp." + uuid.uuid4().hex
    with open(tmp, "wb") as handle:
        handle.write(data)
    os.replace(tmp, path)


def local_source(url):
    """Describe a file that is already in the public generated area."""
    if not isinstance(url, str) or not url.startswith(PUBLIC_PREFIX):
        return None
    relative = url[len(PUBLIC_PREFIX):]
    path = os.path.join(GEN_DIR, relative)
    root = os.path.realpath(GEN_DIR) + os.sep
    if not os.path.realpath(path).startswith(root) or not os.path.isfile(path):
        return None
    ext = os.path.splitext(path)[1].lower()
    return {"url": url, "name": os.path.basename(path),
            "kind": kind_for(ext), "bytes": os.path.getsize(path)}


def ensure_source(url, name=None):
    """Download a source file into the public generated area and return its descriptor."""
    ensure_dirs()
    existing = local_source(url)
    if existing:
        if name:
            existing["name"] = safe_name(name)
        return existing
    data, content_type = fetch_bytes(url)
    ext = ext_for(content_type, url, ".bin")
    digest = hashlib.sha256(data).hexdigest()[:16]
    filename = "src-%s%s" % (digest, ext)
    path = os.path.join(SRC_DIR, filename)
    if not os.path.exists(path):
        write_atomic(path, data)
    return {
        "url": public_for(path),
        "name": safe_name(name) if name else filename,
        "kind": kind_for(ext),
        "bytes": len(data),
    }


def api_request(method, path, key, payload=None, raw=False, timeout=120):
    headers = {
        "Authorization": "Bearer " + key,
        "HTTP-Referer": "https://apimedia.live",
        "X-Title": "ApiMedia Admin",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(OR_BASE + path, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            content = response.read()
            response_headers = dict(response.headers.items())
            status = response.status
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:800]
        raise RuntimeError("OpenRouter HTTP %s: %s" % (exc.code, detail))
    except URLError as exc:
        raise RuntimeError("OpenRouter недоступен: %s" % exc.reason)
    if raw:
        return content, response_headers, status
    try:
        return json.loads(content.decode("utf-8")), response_headers, status
    except (ValueError, UnicodeDecodeError):
        raise RuntimeError("OpenRouter вернул не-JSON ответ")


def reference_parts(sources, limit=16):
    parts = []
    for source in sources or []:
        url = source.get("url") if isinstance(source, dict) else None
        if not url or source.get("kind") == "video":
            continue
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts[:limit]


def save_bytes(data, ext, prefix):
    ensure_dirs()
    filename = "%s-%s%s" % (prefix, uuid.uuid4().hex, ext)
    path = os.path.join(GEN_DIR, filename)
    write_atomic(path, data)
    return {"url": public_for(path), "bytes": len(data), "file": filename}


def generate_image(key, target, prompt, aspect="16:9", resolution=None, sources=None, count=1):
    payload = {
        "model": target,
        "prompt": prompt,
        "n": int(count or 1),
        "response_format": "b64_json",
        "aspect_ratio": aspect_ratio(aspect),
    }
    if resolution:
        tier = str(resolution).strip()
        if tier in ("512", "768", "1K", "1.5K", "2K", "4K"):
            payload["resolution"] = tier
    references = reference_parts(sources)
    if references:
        payload["input_references"] = references
    response, _, _ = api_request("POST", "/images", key, payload, timeout=240)
    usage = response.get("usage") or {}
    items = []
    for item in response.get("data") or []:
        media_type = item.get("media_type") or "image/png"
        ext = ext_for(media_type, "", ".png")
        if item.get("b64_json"):
            try:
                data = base64.b64decode(item["b64_json"])
            except (binascii.Error, ValueError):
                raise RuntimeError("OpenRouter вернул повреждённое изображение")
        elif item.get("url"):
            data, media_type = fetch_bytes(item["url"], 64 * 1024 * 1024)
            ext = ext_for(media_type, item["url"], ".png")
        else:
            continue
        saved = save_bytes(data, ext, "img")
        saved["media_type"] = media_type
        items.append(saved)
    return {"items": items, "usage": usage, "payload": payload}


def submit_video(key, target, prompt, aspect="16:9", duration=5, resolution="720p", sources=None):
    payload = {
        "model": target,
        "prompt": prompt,
        "duration": int(duration or 5),
        "resolution": resolution or "720p",
        "aspect_ratio": aspect_ratio(aspect),
        "generate_audio": False,
    }
    image_sources = [s for s in (sources or []) if isinstance(s, dict)
                     and s.get("url") and s.get("kind") != "video"]
    has_video_source = any(isinstance(s, dict) and s.get("kind") == "video" for s in (sources or []))
    references = reference_parts(image_sources)
    if image_sources:
        if has_video_source:
            # OpenRouter has no general video-to-video input; images become references.
            payload["input_references"] = references
        else:
            payload["frame_images"] = [{
                "type": "image_url",
                "image_url": {"url": image_sources[0]["url"]},
                "frame_type": "first_frame",
            }]
            if len(references) > 1:
                payload["input_references"] = references[1:]
    response, _, _ = api_request("POST", "/videos", key, payload, timeout=90)
    job_id = response.get("id") or response.get("job_id")
    if not job_id:
        raise RuntimeError("OpenRouter не вернул ID задачи: %s" % json.dumps(response)[:300])
    return {"job_id": str(job_id), "raw": response, "usage": response.get("usage") or {},
            "payload": payload}


def video_status(key, job_id):
    response, _, _ = api_request("GET", "/videos/%s" % job_id, key, timeout=45)
    return response


def video_result(key, job_id, status_response=None):
    """Return (state, item, usage) once a job is finished."""
    status = status_response or video_status(key, job_id)
    state = str(status.get("status") or "").lower()
    usage = status.get("usage") or {}
    if state not in ("completed", "succeeded", "done"):
        return state or "pending", None, usage
    data, content_type, _ = api_request(
        "GET", "/videos/%s/content" % job_id, key, raw=True, timeout=240)
    ext = ext_for(content_type, "", ".mp4")
    saved = save_bytes(data, ext, "vid")
    saved["media_type"] = content_type or "video/mp4"
    return "completed", saved, usage


def generate_speech(key, target, text, voice=None):
    payload = {"model": target, "input": str(text or "")}
    if voice:
        payload["voice"] = voice
    data, headers, _ = api_request(
        "POST", "/audio/speech", key, payload, raw=True, timeout=180)
    ext = ext_for(headers.get("Content-Type"), "", ".mp3")
    saved = save_bytes(data, ext, "tts")
    saved["media_type"] = headers.get("Content-Type") or "audio/mpeg"
    return {"items": [saved], "usage": {}, "payload": payload}


def generate(key, model, media_type, prompt, aspect="16:9", duration=5,
             resolution=None, sources=None, voice=None):
    """Single entry point used by the admin API."""
    route_info = route(model, media_type)
    if not route_info.get("supported") or not route_info.get("target"):
        raise ValueError("Нет 1-в-1 аналога: %s" % route_info.get("reason"))
    target, flow = route_info["target"], route_info["flow"]
    if not prompt:
        raise ValueError("Промт не заполнен")
    if flow == "speech":
        out = generate_speech(key, target, prompt, voice)
    elif flow == "video":
        out = submit_video(key, target, prompt, aspect, duration, resolution, sources)
        out["async"] = True
    else:
        out = generate_image(key, target, prompt, aspect, resolution, sources)
        out["async"] = False
    out["route"] = route_info
    return out
