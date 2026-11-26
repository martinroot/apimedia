#!/usr/bin/env python3
"""Admin API for apimedia.live: catalog cleanup, OpenRouter generation, diagnostics and logs."""
import ast
import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import tarfile
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

STATIC_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(STATIC_DIR, "scripts")
sys.path.insert(0, SCRIPTS_DIR)

from openrouter_generate import (  # noqa: E402
    MODEL_MAP, UNSUPPORTED_MODELS, aspect_ratio, ensure_dirs, ensure_source,
    generate as or_generate, route, video_status, video_result,
)

DATA_PATHS = [
    "/var/www/apimedia-live/data.json",
    "/var/www/neuralbox-catalog/data.json",
]
OLD_CATALOG_PATH = "/var/lib/apimedia-admin/old-showcase.json"
DB_NAME = "neuralbox_catalog"
BACKUP_DIR = "/var/backups/apimedia-portal"
LOG_DIR = "/var/log/apimedia-admin"
LOG_PATH = os.path.join(LOG_DIR, "actions.jsonl")
LIKES_PATH = "/var/lib/apimedia-admin/likes.json"
REG_PATH = "/var/lib/apimedia-admin/registrations.jsonl"
LIKE_LOCK = threading.Lock()
PORTAL_API = "/home/claudeg/portal/api.py"
OR_ENV = "/etc/apimedia-or.env"
LOCK = threading.Lock()
LOG_LOCK = threading.Lock()
JOB_LOCK = threading.Lock()
JOBS = {}

with open("/etc/apimedia-admin.env", encoding="utf-8") as f:
    CFG = {}
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            CFG[k] = v.strip().strip('"').strip("'")
ADMIN_USER = CFG["ADMIN_USER"]
ADMIN_SALT = CFG["ADMIN_SALT"]
ADMIN_HASH = CFG["ADMIN_HASH"]

OR_KEY = CFG.get("OPENROUTER_API_KEY", "")
if os.path.exists(OR_ENV):
    try:
        with open(OR_ENV, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("OPENROUTER_API_KEY="):
                    OR_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass

FALLBACK_MODELS = {
    "img2img": [
        {"id": "grok-imagine-image", "name": "Grok Imagine Image"},
        {"id": "grok-imagine-image-2.0", "name": "Grok Imagine Image 2.0"},
        {"id": "grok-imagine-image-quality", "name": "Grok Imagine Image Quality"},
    ],
    "dual": [
        {"id": "grok-imagine-image", "name": "Grok Imagine Image (2 images)"},
        {"id": "grok-imagine-image-2.0", "name": "Grok Imagine Image 2.0 (2 images)"},
        {"id": "grok-imagine-image-quality", "name": "Grok Imagine Image Quality (2 images)"},
    ],
    "video": [
        {"id": "grok-imagine-video", "name": "Grok Imagine Video"},
        {"id": "grok-imagine-video-1.5", "name": "Grok Imagine Video 1.5"},
    ],
}

PROVIDER_RULES = [
    ("higgsfield", "higgsfield"), ("bytedance", "bytedance"),
    ("seedance", "bytedance"), ("nano-banana", "google"),
    ("google/", "google"), ("veo3", "google"), ("gpt-image", "openai"),
    ("openai/", "openai"), ("4o-image", "openai"), ("kling", "kling"),
    ("wan/", "wan"), ("midjourney", "midjourney"), ("V5_5", "midjourney"),
    ("V6", "midjourney"), ("grok", "xai"), ("eleven", "elevenlabs"),
    ("seedream", "seedream"), ("hailuo", "minimax"),
    ("neuralbox", "apimedia"), ("edit/", "apimedia"),
    ("apimedia", "apimedia"), ("lockstep", "lockstep"),
]


def authorized(handler):
    header = handler.headers.get("Authorization", "")
    if not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header[6:]).decode("utf-8")
        user, password = raw.split(":", 1)
    except Exception:
        return False
    digest = hashlib.sha256((ADMIN_SALT + password).encode("utf-8")).hexdigest()
    return hmac.compare_digest(user, ADMIN_USER) and hmac.compare_digest(digest, ADMIN_HASH)


def local_thumb(url):
    if not url:
        return ""
    prefix = "https://cdn.neuralbox.io/"
    if url.startswith(prefix):
        return "/portfolio/media/" + url[len(prefix):]
    return url


def load_data():
    with open(DATA_PATHS[0], encoding="utf-8") as f:
        return json.load(f)


def backup_data():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(BACKUP_DIR, "admin-delete-%s.tar.gz" % ts)
    with tarfile.open(path, "w:gz") as archive:
        for data_path in DATA_PATHS:
            if os.path.exists(data_path):
                arc = ("apimedia-live-data.json" if "apimedia-live" in data_path
                       else "neuralbox-catalog-data.json")
                archive.add(data_path, arcname=arc)
    return path


def write_data(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for data_path in DATA_PATHS:
        tmp = data_path + ".tmp.%d" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(tmp, data_path)


def portal_generation_config():
    """Read the real provider model list from the old portal source (no secrets)."""
    models = FALLBACK_MODELS
    backend = "openrouter"
    try:
        with open(PORTAL_API, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if not isinstance(target, ast.Name):
                    continue
                if target.id == "GENERATION_MODELS":
                    models = ast.literal_eval(node.value)
                elif target.id == "GENERATION_BACKEND":
                    if isinstance(node.value, ast.Call) and len(node.value.args) >= 2:
                        backend = ast.literal_eval(node.value.args[1])
    except Exception:
        pass
    return backend, models


def provider_for(model):
    name = str(model or "").strip()
    for needle, provider in PROVIDER_RULES:
        if needle.lower() in name.lower():
            return provider
    return name.split("/", 1)[0].lower() if "/" in name else (name.lower() or "unknown")


def log_event(event, detail=None, cost=0.0, error=None, status="ok"):
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "admin",
        "event": event,
        "status": status,
        "cost_usd": round(float(cost or 0), 6),
        "error": error or "",
        "detail": detail or {},
    }
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with LOG_LOCK:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return entry


def db_generation_logs(limit=200):
    entries = []
    try:
        out = subprocess.run(
            ["mysql", "-N", "-B", "motionfy", "-e",
             "SELECT ts,job_id,status,cost_usd,IFNULL(error,''),IFNULL(preview,''),IFNULL(request_json,'') FROM generations ORDER BY ts DESC LIMIT %d" % limit],
            capture_output=True, text=True, timeout=5,
        ).stdout
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) < 7:
                continue
            media_files = []
            try:
                request = json.loads(parts[6]) if parts[6] else {}
                for url in (request.get("input_urls") or []) + (request.get("refs") or []):
                    media_files.append({"url": url, "name": source_name(url), "kind": "image"})
                video_url = ((request.get("params") or {}).get("input") or {}).get("video_url")
                if video_url:
                    media_files.append({"url": video_url, "name": source_name(video_url), "kind": "video"})
            except Exception:
                pass
            result_files = []
            if parts[5]:
                result_files = [{"url": parts[5], "name": source_name(parts[5]), "kind": "image"}]
            entries.append({
                "ts": parts[0].replace(" ", "T") + "Z", "source": "db",
                "event": "generation", "status": parts[2],
                "cost_usd": float(parts[3]) if parts[3] not in ("", "NULL") else 0.0,
                "error": parts[4], "detail": {"job_id": parts[1]},
                "media_files": media_files, "result_files": result_files,
            })
    except Exception:
        pass
    return entries


def diagnostics_payload():
    backend, models = portal_generation_config()
    supported_ids = sorted({m["id"] for values in models.values() for m in values})
    data = load_data()
    posts = data["posts"]
    model_counts = Counter(str(p.get("model") or "") for p in posts if p.get("model"))
    provider_counts = Counter(provider_for(m) for m in model_counts)
    missing_models = [
        {"model": m, "count": n, "provider": provider_for(m)}
        for m, n in sorted(model_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if m not in supported_ids
    ]
    scripts = []
    for provider, count in sorted(provider_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        path = os.path.join(SCRIPTS_DIR, provider + ".py")
        scripts.append({"provider": provider, "models": count, "path": path,
                        "exists": os.path.isfile(path)})
    routed = {}
    unsupported = []
    supported_posts = 0
    for model, count in model_counts.items():
        info = route(model)
        key = info["note"] + ":" + info["flow"]
        routed.setdefault(key, {"count": 0, "models": 0, "flow": info["flow"], "note": info["note"]})
        routed[key]["count"] += count
        routed[key]["models"] += 1
        if info.get("supported"):
            supported_posts += count
        else:
            unsupported.append({"model": model, "count": count,
                                "reason": info.get("reason") or "Нет 1-в-1 аналога"})
    unsupported.sort(key=lambda x: -x["count"])
    live_supported_models = [model for model in model_counts
                             if route(model).get("supported")]
    return {
        "backend": backend,
        "generation_backend": "openrouter" if OR_KEY else "not-configured",
        "supported_models": models,
        "supported_ids": supported_ids,
        "catalog_posts": len(posts),
        "catalog_models": len(model_counts),
        "missing_models": missing_models,
        "scripts": scripts,
        "missing_scripts": [s for s in scripts if not s["exists"]],
        "scripts_dir": SCRIPTS_DIR,
        "openrouter_models": len(live_supported_models),
        "openrouter_routing": sorted(routed.values(), key=lambda x: -x["count"]),
        "openrouter_supported_posts": supported_posts,
        "openrouter_unsupported_posts": len(posts) - supported_posts,
        "openrouter_unsupported_models": unsupported,
    }



# --- Selective import from the old portal showcase (showcase.json -> MySQL) --
_OLD_CACHE = {"mtime": 0, "posts": []}
OLD_PORTAL_MEDIA_BASE = "https://apimedia.live"
OLD_SHOWCASE_DIR = "/var/www/apimedia-live/showcase"


def old_portal_int_id(raw):
    text = str(raw or "")
    match = re.search(r"(\d{4,})", text)
    if match:
        n = int(match.group(1))
        return n if n < 10 ** 15 else n % (10 ** 14)
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16) & 0x7fffffff


def old_portal_url(path):
    if not isinstance(path, str) or not path.strip():
        return ""
    path = path.strip()
    if path.startswith(("http://", "https://")):
        return path
    return OLD_PORTAL_MEDIA_BASE + (path if path.startswith("/") else "/" + path)


def old_portal_post(raw):
    old_id = str(raw.get("id") or "")
    title = str(raw.get("name") or "")[:140]
    prompt = " ".join(str(raw.get(k) or "") for k in (
        "prompt", "description", "image_prompt_positive", "video_prompt_positive"
    )).strip()
    model = str(raw.get("provider_model") or raw.get("method") or raw.get("template_id") or "")
    outputs = [old_portal_url(x) for x in (raw.get("outputs") or []) if isinstance(x, str)]
    video = old_portal_url(raw.get("video_url") or raw.get("gif_url"))
    image = old_portal_url(raw.get("generated_image") or raw.get("result_image"))
    result = [u for u in outputs if u]
    for extra in (video, image):
        if extra and extra not in result:
            result.append(extra)
    refs = [old_portal_url(x) for x in (raw.get("source_image"), raw.get("image1"), raw.get("image2")) if x]
    refs = [u for u in refs if u]
    media_type = "video" if (video or any(".mp4" in u for u in result)) else "image"
    if not video and result and all(u.lower().endswith((".mp3", ".wav", ".flac")) for u in result):
        media_type = "audio"
    topics = raw.get("tags") or raw.get("categories") or []
    if isinstance(topics, str):
        topics = [topics]
    created = raw.get("created_at")
    try:
        created_at = datetime.fromtimestamp(float(created), timezone.utc).isoformat()
    except (TypeError, ValueError):
        created_at = str(created or "")
    return {
        "id": old_portal_int_id(old_id), "legacy_id": old_id,
        "public_token": old_id, "prompt": prompt, "model": model,
        "task_type": media_type, "media_type": media_type, "topics": topics[:8],
        "like_count": int(raw.get("likes") or 0), "created_at": created_at,
        "featured": False, "liked": False, "status": "active",
        "title_ru": title, "title_en": title,
        "description_ru": str(raw.get("description") or "")[:500], "description_en": "",
        "notice": None, "task_db_id": None, "user_id": None, "aspect": None,
        "thumb": old_portal_url(raw.get("generated_image") or raw.get("split_preview") or (result[0] if result else "")),
        "preview": old_portal_url(raw.get("split_preview") or (result[0] if result else "")),
        "result": result, "input_thumbs": refs, "input_urls": refs, "refs": refs,
        "params": {k: raw.get(k) for k in (
            "template_id", "provider_model", "type", "category", "cost_usd",
            "generation_sec", "total_sec", "method", "image_prompt_negative",
            "video_prompt_negative", "foley_prompt"
        ) if raw.get(k) not in (None, "")},
        "source": "old_portal",
    }


def old_catalog_posts():
    try:
        mtime = os.path.getmtime(OLD_CATALOG_PATH)
    except OSError:
        return []
    if _OLD_CACHE["posts"] and _OLD_CACHE["mtime"] == mtime:
        return _OLD_CACHE["posts"]
    try:
        with open(OLD_CATALOG_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    posts = data if isinstance(data, list) else (data.get("showcase") or data.get("posts") or [])
    posts = [old_portal_post(p) for p in posts if isinstance(p, dict)]
    _OLD_CACHE["mtime"] = mtime
    _OLD_CACHE["posts"] = posts
    return posts


def mysql_run(sql, timeout=180):
    try:
        proc = subprocess.run(
            ["mysql", "--batch", "--raw", "--skip-column-names", "-NBe", sql],
            capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("MySQL timeout")
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip()[:500])
    return proc.stdout


def imported_post_ids():
    out = mysql_run("SELECT id FROM %s.gallery_posts" % DB_NAME)
    ids = set()
    for line in out.splitlines():
        try:
            ids.add(int(line.strip()))
        except ValueError:
            pass
    return ids


def sql_val(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("\\", "\\\\").replace("'", "\\'")
    return "'" + text + "'"


def sql_array(value):
    return json.dumps(value if isinstance(value, list) else [], ensure_ascii=False)


def sql_object(value):
    return json.dumps(value if isinstance(value, dict) else {}, ensure_ascii=False)


POST_COLUMNS = [
    "id", "public_token", "prompt", "model", "task_type", "media_type",
    "topics", "like_count", "created_at", "featured", "liked", "status",
    "title_ru", "title_en", "description_ru", "description_en", "notice",
    "task_db_id", "user_id", "aspect", "thumb_url", "preview_url",
    "result_urls", "input_thumbs", "input_urls", "refs", "params", "source",
]
POST_UPDATE = ", ".join("%s=VALUES(%s)" % (c, c) for c in POST_COLUMNS if c != "id")


def build_post_sql(post):
    values = [
        post.get("id"), post.get("public_token") or "", post.get("prompt") or "",
        post.get("model") or "", post.get("task_type") or "", post.get("media_type") or "",
        sql_array(post.get("topics")), post.get("like_count") or 0, post.get("created_at"),
        1 if post.get("featured") else 0, 1 if post.get("liked") else 0,
        post.get("status") or "active",
        post.get("title_ru") or "", post.get("title_en") or "",
        post.get("description_ru") or "", post.get("description_en") or "",
        post.get("notice"), post.get("task_db_id"), post.get("user_id"),
        post.get("aspect"), post.get("thumb"), post.get("preview"),
        sql_array(post.get("result")), sql_array(post.get("input_thumbs")),
        sql_array(post.get("input_urls")), sql_array(post.get("refs")),
        sql_object(post.get("params")), post.get("source") or "apimedia",
    ]
    return "INSERT INTO %s.gallery_posts (%s) VALUES (%s) ON DUPLICATE KEY UPDATE %s" % (
        DB_NAME, ", ".join(POST_COLUMNS), ", ".join(sql_val(v) for v in values), POST_UPDATE)


def build_media_sql(post, seen):
    lines = []
    groups = (
        (post.get("thumb"), "thumb"), (post.get("preview"), "preview"),
        (post.get("result"), "result"), (post.get("input_thumbs"), "input"),
        (post.get("input_urls"), "input"), (post.get("refs"), "refs"),
    )
    for raw, category in groups:
        urls = raw if isinstance(raw, list) else [raw]
        for url in urls:
            if not isinstance(url, str) or not url.startswith(("http://", "https://")):
                continue
            digest = hashlib.md5(url.encode("utf-8")).hexdigest()
            key = (post.get("id"), digest)
            if key in seen:
                continue
            seen.add(key)
            local = urlparse(url).path.lstrip("/")
            lines.append(
                "INSERT IGNORE INTO %s.media_files (post_id,category,url,url_hash,local_path) VALUES (%s,%s,%s,%s,%s)" % (
                    DB_NAME, int(post.get("id") or 0), sql_val(category),
                    sql_val(url), sql_val(digest), sql_val(local)))
    return lines


def old_media_kind(url):
    path = str(url or "").lower().split("?", 1)[0]
    if path.endswith((".mp4", ".mov", ".webm", ".m4v", ".avi")):
        return "video"
    if path.endswith((".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac")):
        return "audio"
    return "image"


def old_media_available(url):
    if not isinstance(url, str) or not url:
        return False
    name = os.path.basename(url.split("?", 1)[0])
    return bool(name) and os.path.isfile(os.path.join(OLD_SHOWCASE_DIR, name))


def old_item_media(post):
    """Плоский список медиа шаблона + честные счётчики материалов."""
    seen = set()
    media = []
    for role, urls in (("result", post.get("result") or []),
                       ("ref", post.get("refs") or [])):
        for url in urls:
            if not url or url in seen:
                continue
            seen.add(url)
            available = old_media_available(url)
            media.append({
                "url": url if available else "",
                "name": os.path.basename(url),
                "kind": old_media_kind(url),
                "role": role,
                "available": available,
            })
    counts = {
        "result": sum(1 for m in media if m["role"] == "result"),
        "refs": sum(1 for m in media if m["role"] == "ref"),
        "inputs": len(post.get("input_urls") or []),
        "total": len(media),
        "available": sum(1 for m in media if m["available"]),
    }
    return media, counts


def old_catalog_item(post, in_db):
    title = post.get("title_ru") or post.get("title_en") or post.get("prompt") or ""
    thumb = local_thumb(post.get("local_thumb") or post.get("thumb") or "")
    if thumb and thumb.startswith(OLD_PORTAL_MEDIA_BASE + "/") and not old_media_available(thumb):
        thumb = ""
    media, counts = old_item_media(post)
    return {
        "id": post.get("id"), "public_token": post.get("public_token") or "",
        "title": str(title)[:140], "type": post.get("media_type") or post.get("task_type") or "",
        "model": post.get("model") or "", "topics": post.get("topics") or [],
        "in_db": bool(in_db), "created_at": post.get("created_at"),
        "thumb": thumb, "source": post.get("source") or "",
        "prompt": str(post.get("prompt") or "")[:220],
        "media_counts": counts,
        "media": media,
    }


def api_old_catalog(query):
    posts = old_catalog_posts()
    db_ids = imported_post_ids()
    state = (query.get("state") or ["missing"])[0]
    media_type = (query.get("media_type") or [""])[0]
    model = (query.get("model") or [""])[0]
    search = (query.get("search") or [""])[0].strip().lower()
    try:
        limit = min(max(int((query.get("limit") or ["60"])[0]), 1), 200)
        offset = max(int((query.get("offset") or ["0"])[0]), 0)
    except ValueError:
        limit, offset = 60, 0
    items = []
    for post in posts:
        in_db = post.get("id") in db_ids
        if state == "missing" and in_db:
            continue
        if state == "imported" and not in_db:
            continue
        if media_type and str(post.get("media_type") or "") != media_type:
            continue
        if model and model.lower() not in str(post.get("model") or "").lower():
            continue
        if search:
            haystack = " ".join(str(post.get(k) or "") for k in
                                ("id", "title_ru", "title_en", "model", "prompt", "public_token")).lower()
            if search not in haystack:
                continue
        items.append(old_catalog_item(post, in_db))
    items.sort(key=lambda x: (x["in_db"], -(x["id"] or 0)))
    return {"total": len(items), "missing_total": sum(1 for p in posts if p.get("id") not in db_ids),
            "imported_total": sum(1 for p in posts if p.get("id") in db_ids),
            "limit": limit, "offset": offset, "posts": items[offset:offset + limit]}


def api_old_catalog_import(body):
    ids = body.get("ids") or []
    if not isinstance(ids, list) or not ids:
        raise ValueError("Выберите хотя бы одну генерацию")
    if len(ids) > 200:
        raise ValueError("Максимум 200 генераций за один импорт")
    wanted = []
    for value in ids:
        try:
            wanted.append(int(value))
        except (TypeError, ValueError):
            raise ValueError("Некорректный ID: %s" % str(value)[:40])
    posts_by_id = {p.get("id"): p for p in old_catalog_posts() if isinstance(p.get("id"), int)}
    selected = [posts_by_id[i] for i in wanted if i in posts_by_id]
    if not selected:
        raise ValueError("Выбранные генерации не найдены в старом каталоге")
    dry_run = bool(body.get("dry_run"))
    preview = [{"id": p["id"], "title": p.get("title_ru") or p.get("model")} for p in selected]
    if dry_run:
        return {"ok": True, "dry_run": True, "count": len(selected), "posts": preview}
    lines = ["START TRANSACTION;"]
    seen = set()
    for post in selected:
        lines.append(build_post_sql(post) + ";")
        lines.extend(build_media_sql(post, seen))
    lines.append("COMMIT;")
    mysql_run("\n".join(lines))
    detail = {"ids": [p["id"] for p in selected], "count": len(selected),
              "dry_run": False, "source": "old_catalog"}
    log_event("import_old_catalog", detail)
    return {"ok": True, "dry_run": False, "count": len(selected), "posts": preview}

def source_name(url):
    try:
        name = os.path.basename(urlparse(str(url or "")).path)
    except Exception:
        name = ""
    return name or "source"


def repeat_payload(post):
    model = str(post.get("model") or "")
    prompt = (post.get("prompt") or post.get("description_ru")
              or post.get("title_ru") or post.get("title_en") or "")
    media_type = post.get("media_type") or post.get("task_type") or ""
    sources = []
    candidates = []
    for url in post.get("input_urls") or []:
        candidates.append((url, source_name(url)))
    params = post.get("params") or {}
    video_url = (params.get("input") or {}).get("video_url") if isinstance(params, dict) else None
    if video_url:
        candidates.append((video_url, source_name(video_url)))
    if not candidates:
        for url in post.get("refs") or []:
            candidates.append((url, source_name(url)))
    seen = set()
    for url, name in candidates:
        if not url or url in seen:
            continue
        seen.add(url)
        try:
            sources.append(ensure_source(url, name))
        except Exception as exc:
            log_event("repeat_source_error", {"id": post.get("id"), "url": str(url)[:180]},
                      error=str(exc)[:250], status="error")
            sources.append({"url": url, "name": name, "kind": "image",
                            "error": str(exc)[:250]})
    info = route(model, media_type)
    return {
        "id": post.get("id"),
        "prompt": prompt,
        "model": model,
        "provider": provider_for(model),
        "type": media_type,
        "task_type": post.get("task_type") or "",
        "aspect": post.get("aspect") or "",
        "aspect_ratio": aspect_ratio(post.get("aspect")),
        "title": post.get("title_ru") or post.get("title_en") or "",
        "sources": sources,
        "params": params,
        "target": info["target"],
        "flow": info["flow"],
        "note": info["note"],
        "supported": bool(info.get("supported")),
        "reason": info.get("reason") or "",
        "media_files": sources,
    }


def normalize_sources(raw_sources):
    result = []
    for item in raw_sources or []:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not url:
            continue
        try:
            result.append(ensure_source(url, item.get("name")))
        except Exception as exc:
            raise ValueError("Не удалось подготовить исходник %s: %s" % (
                str(item.get("name") or url)[:80], str(exc)[:180]))
    return result


def start_video_job(job_id, key, detail, prompt, model, media_type, aspect,
                    duration, resolution, sources):
    with JOB_LOCK:
        JOBS[job_id] = {"id": job_id, "status": "submitted", "progress": "Задача отправлена в OpenRouter",
                        "result_url": "", "cost_usd": 0, "error": "", "detail": detail}

    def worker():
        for attempt in range(64):
            time.sleep(15)
            try:
                status = video_status(key, job_id)
                state = str(status.get("status") or "pending").lower()
                with JOB_LOCK:
                    JOBS[job_id].update({
                        "status": state,
                        "progress": "Опрос OpenRouter: %s" % state,
                    })
                if state in ("completed", "succeeded", "done"):
                    final_state, item, usage = video_result(key, job_id, status)
                    cost = float((usage or {}).get("cost") or 0)
                    with JOB_LOCK:
                        JOBS[job_id].update({
                            "status": "completed", "progress": "Готово",
                            "result_url": item["url"] if item else "",
                            "cost_usd": round(cost, 6),
                        })
                    log_event("generate_video", dict(detail, job_id=job_id,
                              result_url=item.get("url") if item else "",
                              result_files=[item] if item else []),
                              cost=cost, status="ok")
                    return
                if state in ("failed", "error", "cancelled", "canceled"):
                    message = str(status.get("error") or "OpenRouter отклонил задачу")[:300]
                    with JOB_LOCK:
                        JOBS[job_id].update({"status": "failed", "progress": "Ошибка", "error": message})
                    log_event("generate_video", dict(detail, job_id=job_id),
                              error=message, status="error")
                    return
            except Exception as exc:
                message = str(exc)[:300]
                with JOB_LOCK:
                    JOBS[job_id].update({"status": "failed", "progress": "Ошибка", "error": message})
                log_event("generate_video", dict(detail, job_id=job_id),
                          error=message, status="error")
                return
        message = "Видео не готово за 16 минут"
        with JOB_LOCK:
            JOBS[job_id].update({"status": "timeout", "progress": message, "error": message})
        log_event("generate_video", dict(detail, job_id=job_id), error=message, status="error")

    threading.Thread(target=worker, daemon=True, name="or-video-%s" % job_id).start()


def _load_json_map(path):
    try:
        with open(path, encoding="utf-8") as f:
            value = json.load(f)
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def load_likes():
    return _load_json_map(LIKES_PATH)


def save_likes(data):
    os.makedirs(os.path.dirname(LIKES_PATH), exist_ok=True)
    tmp = LIKES_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, LIKES_PATH)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/likes":
            voter = (parse_qs(parsed.query).get("voter") or [""])[0][:100]
            with LIKE_LOCK:
                data = load_likes()
            deltas = {}
            liked = {}
            for raw_id, rec in data.items():
                voters = (rec or {}).get("voters") or []
                if not voters:
                    continue
                try:
                    sid = int(raw_id)
                except (TypeError, ValueError):
                    continue
                deltas[sid] = len(voters)
                if voter and voter in voters:
                    liked[sid] = True
            return self._json(200, {"deltas": deltas, "liked": liked})
        if path == "/api/status":
            return self._json(200, {"ok": True, "posts": len(load_data()["posts"]),
                                    "generation": "openrouter" if OR_KEY else "not-configured"})
        if path == "/api/job":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            job_id = (parse_qs(parsed.query).get("id") or [None])[0]
            with JOB_LOCK:
                job = JOBS.get(str(job_id))
            if not job:
                return self._json(404, {"error": "Задача не найдена"})
            return self._json(200, dict(job))
        if path == "/api/old-catalog":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            try:
                self._json(200, api_old_catalog(parse_qs(parsed.query)))
            except Exception as exc:
                self._json(500, {"error": str(exc)[:300]})
            return
        if path == "/api/posts":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            data = load_data()
            posts = []
            for p in data["posts"]:
                topics = p.get("topics") or []
                if isinstance(topics, str):
                    topics = [topics]
                posts.append({
                    "id": p.get("id"),
                    "title": p.get("title_ru") or p.get("title_en") or "(без названия)",
                    "type": p.get("media_type") or "",
                    "model": p.get("model") or "",
                    "topic": topics[0] if topics else "",
                    "thumb": local_thumb(p.get("thumb")),
                })
            return self._json(200, {"posts": posts})
        if path == "/api/providers":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            backend, models = portal_generation_config()
            options = []
            for model, (target, flow, note) in MODEL_MAP.items():
                options.append({"id": model, "target": target, "flow": flow, "note": note})
            return self._json(200, {
                "backend": backend,
                "generation_backend": "openrouter" if OR_KEY else "not-configured",
                "models": models,
                "supported_ids": sorted({m["id"] for v in models.values() for m in v}),
                "providers": sorted({provider_for(m["id"]) for v in models.values() for m in v}),
                "openrouter_options": options,
            })
        if path == "/api/diagnostics":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            return self._json(200, diagnostics_payload())
        if path == "/api/logs":
            if not authorized(self):
                return self._json(401, {"error": "Не авторизован"})
            entries = []
            try:
                with open(LOG_PATH, encoding="utf-8") as f:
                    entries = [json.loads(line) for line in f if line.strip()]
            except FileNotFoundError:
                pass
            except Exception:
                pass
            entries.extend(db_generation_logs())
            for entry in entries:
                det = entry.get("detail") or {}
                for field in ("media_files", "result_files", "items"):
                    if field not in entry and field in det:
                        entry[field] = det[field]
            entries.sort(key=lambda e: e.get("ts", ""), reverse=True)
            entries = entries[:200]
            return self._json(200, {
                "entries": entries,
                "summary": {
                    "total": len(entries),
                    "errors": sum(1 for e in entries if e.get("status") == "error" or e.get("error")),
                    "cost_usd": round(sum(float(e.get("cost_usd") or 0) for e in entries), 6),
                },
            })
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/register":
            body = self._body()
            name = str(body.get("name") or "").strip()[:120]
            email = str(body.get("email") or "").strip().lower()[:200]
            password = str(body.get("password") or "")
            if not name or "@" not in email or len(password) < 6:
                return self._json(400, {"error": "Invalid registration data"})
            salt = os.urandom(16).hex()
            digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
            os.makedirs(os.path.dirname(REG_PATH), exist_ok=True)
            with open(REG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "name": name, "email": email, "salt": salt,
                    "password_hash": digest,
                    "post": str(body.get("post") or "")[:40],
                }, ensure_ascii=False) + "\n")
            return self._json(200, {"ok": True})
        if path == "/api/likes":
            body = self._body()
            try:
                sid = int(body.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"error": "Invalid post id"})
            voter = str(body.get("voter") or "")[:100]
            want = bool(body.get("liked"))
            if not voter:
                return self._json(400, {"error": "Missing voter"})
            with LIKE_LOCK:
                data = load_likes()
                rec = data.get(str(sid)) or {"voters": []}
                voters = rec.get("voters") or []
                if want and voter not in voters:
                    voters.append(voter)
                if not want and voter in voters:
                    voters.remove(voter)
                data[str(sid)] = {"voters": voters}
                save_likes(data)
                delta = len(voters)
            return self._json(200, {"ok": True, "id": sid, "delta": delta, "liked": want})
        if not authorized(self):
            return self._json(401, {"error": "Не авторизован"})
        if path == "/api/delete":
            body = self._body()
            ids = body.get("ids") or []
            if not isinstance(ids, list) or not ids:
                return self._json(400, {"error": "Не переданы ID шаблонов"})
            try:
                idset = {int(i) for i in ids}
            except (TypeError, ValueError):
                return self._json(400, {"error": "Некорректные ID"})
            with LOCK:
                data = load_data()
                before = len(data["posts"])
                data["posts"] = [p for p in data["posts"] if p.get("id") not in idset]
                deleted = before - len(data["posts"])
                if deleted:
                    backup_data()
                    write_data(data)
            remaining = len(data["posts"])
            log_event("delete", {"requested": len(idset), "deleted": deleted, "remaining": remaining})
            return self._json(200, {"deleted": deleted, "remaining": remaining})
        if path == "/api/repeat":
            body = self._body()
            try:
                post_id = int(body.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"error": "Некорректный ID"})
            post = next((p for p in load_data()["posts"] if p.get("id") == post_id), None)
            if not post:
                return self._json(404, {"error": "Шаблон не найден"})
            payload = repeat_payload(post)
            log_event("repeat", {"id": post_id, "model": payload["model"],
                                 "provider": payload["provider"],
                                 "sources": len(payload["sources"]),
                                 "media_files": payload["media_files"],
                                 "supported": payload["supported"],
                                 "reason": payload["reason"],
                                 "target": payload["target"]})
            return self._json(200, payload)
        if path == "/api/old-catalog/import":
            body = self._body()
            try:
                result = api_old_catalog_import(body)
                self._json(200, result)
            except Exception as exc:
                self._json(400, {"error": str(exc)[:300]})
            return
        if path == "/api/generate":
            body = self._body()
            prompt = str(body.get("prompt") or "").strip()
            model = str(body.get("model") or "apimedia").strip()
            media_type = str(body.get("type") or "image").strip()
            aspect = str(body.get("aspect") or body.get("aspect_ratio") or "16:9").strip()
            duration = body.get("duration") or 5
            resolution = str(body.get("resolution") or "720p").strip()
            detail = {"model": model, "provider": body.get("provider") or "",
                      "type": media_type, "prompt_len": len(prompt)}
            if not prompt:
                return self._json(400, {"error": "Заполните описание задачи"})
            if media_type not in ("video", "image", "logo", "presentation", "voice", "music"):
                return self._json(400, {"error": "Неизвестный тип генерации"})
            if not OR_KEY:
                log_event("generate", detail, error="OPENROUTER_API_KEY не настроен", status="error")
                return self._json(503, {"error": "OpenRouter не настроен на сервере"})
            if media_type == "music":
                log_event("generate", detail, error="OpenRouter не генерирует музыку", status="error")
                return self._json(422, {"error": "Музыка через OpenRouter недоступна"})
            info = route(model, media_type)
            if not info.get("supported") or not info.get("target"):
                message = "Нет 1-в-1 аналога: %s" % info.get("reason")
                log_event("generate", dict(detail, reason=info.get("reason")),
                          error=message, status="unsupported")
                return self._json(422, {"error": message, "route": info})
            try:
                sources = normalize_sources(body.get("sources"))
                detail["sources"] = len(sources)
                detail["media_files"] = sources
                out = or_generate(OR_KEY, model, media_type, prompt, aspect,
                                  duration, resolution, sources, body.get("voice"))
            except Exception as exc:
                message = str(exc)[:400]
                log_event("generate", detail, error=message, status="error")
                return self._json(502, {"error": message})
            route_info = out.get("route") or {}
            detail.update({"target": route_info.get("target"), "flow": route_info.get("flow"),
                           "note": route_info.get("note")})
            usage = out.get("usage") or {}
            cost = float(usage.get("cost") or 0)
            if out.get("async"):
                job_id = out.get("job_id")
                start_video_job(job_id, OR_KEY, detail, prompt, model, media_type,
                                aspect, duration, resolution, sources)
                log_event("generate", dict(detail, job_id=job_id, result_files=[]),
                          status="submitted")
                return self._json(200, {"status": "submitted", "job_id": job_id,
                                        "route": route_info,
                                        "message": "Видео отправлено в OpenRouter. Ожидайте результат."})
            items = out.get("items") or []
            log_event("generate", dict(detail, items=[i.get("url") for i in items],
                                       result_files=items),
                      cost=cost, status="ok")
            return self._json(200, {"status": "completed", "items": items,
                                    "usage": usage, "route": route_info})
        return self._json(404, {"error": "Not found"})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    ensure_dirs()
    server = ThreadingHTTPServer(("127.0.0.1", 8901), Handler)
    server.serve_forever()
