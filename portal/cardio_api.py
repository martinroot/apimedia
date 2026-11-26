#!/usr/bin/env python3
"""Standalone Cardio -> OpenRouter bridge.

This service has no imports from the Motionfy portal and can be copied to another
server as a single Python file. Configuration is supplied through environment
variables; secrets and request bodies are never logged.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web

OPENROUTER_URL = os.getenv("CARDIO_OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
API_KEY = os.getenv("OPENROUTER_API_KEY", "")
HOST = os.getenv("CARDIO_HOST", "127.0.0.1")
PORT = int(os.getenv("CARDIO_PORT", "8898"))
AUTH_TOKEN = os.getenv("CARDIO_AUTH_TOKEN", "")
MAX_BODY_BYTES = int(os.getenv("CARDIO_MAX_BODY_BYTES", str(12 * 1024 * 1024)))
MAX_IMAGE_BYTES = int(os.getenv("CARDIO_MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))
RATE_LIMIT = int(os.getenv("CARDIO_RATE_LIMIT", "30"))
RATE_WINDOW = int(os.getenv("CARDIO_RATE_WINDOW_SEC", "60"))
ALLOWED_MODELS = {
    x.strip() for x in os.getenv(
        "CARDIO_ALLOWED_MODELS",
        "google/gemini-2.5-flash-lite,openai/gpt-6-luna,qwen/qwen3-vl-30b-a3b-instruct,openai/gpt-5-nano,google/gemini-3.1-flash-lite",
    ).split(",") if x.strip()
}

_hits: dict[str, deque[float]] = defaultdict(deque)
_logs: deque[dict[str, Any]] = deque(maxlen=200)
ADMIN_HTML = Path(__file__).with_name("cardio_admin.html")


def _client_ip(request: web.Request) -> str:
    return (request.headers.get("X-Forwarded-For") or request.remote or "unknown").split(",")[0].strip()


def _authorized(request: web.Request) -> bool:
    if not AUTH_TOKEN:
        return True
    value = request.headers.get("Authorization", "")
    return value == f"Bearer {AUTH_TOKEN}"


def _rate_ok(ip: str) -> bool:
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] >= RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return False
    q.append(now)
    return True


def _image_bytes(content: Any) -> int:
    if not isinstance(content, list):
        return 0
    total = 0
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "image_url":
            continue
        image_url = (part.get("image_url") or {}).get("url", "")
        if not isinstance(image_url, str) or not image_url.startswith("data:image/"):
            continue
        try:
            encoded = image_url.split(",", 1)[1]
            total += len(base64.b64decode(encoded, validate=True))
        except (ValueError, IndexError):
            raise ValueError("invalid image data URL")
    return total


async def health(_: web.Request) -> web.Response:
    return web.json_response({"ok": True, "service": "cardio", "models": sorted(ALLOWED_MODELS)})


async def admin_page(_: web.Request) -> web.Response:
    return web.FileResponse(ADMIN_HTML)


async def admin_logs(_: web.Request) -> web.Response:
    return web.json_response({"logs": list(reversed(_logs))})


async def chat(request: web.Request) -> web.Response:
    started = time.monotonic()
    log = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "model": "", "status": 0,
           "latency_ms": 0, "has_image": False, "request_bytes": request.content_length or 0}
    if not _authorized(request):
        return web.json_response({"error": "Unauthorized"}, status=401)
    if not _rate_ok(_client_ip(request)):
        return web.json_response({"error": "rate limit exceeded"}, status=429)
    if request.content_length and request.content_length > MAX_BODY_BYTES:
        return web.json_response({"error": "request too large"}, status=413)
    try:
        body = await request.json(loads=json.loads)
    except (json.JSONDecodeError, ValueError):
        return web.json_response({"error": "invalid JSON"}, status=400)
    if not isinstance(body, dict):
        return web.json_response({"error": "JSON object required"}, status=400)

    model = body.get("model")
    log["model"] = model or ""
    messages = body.get("messages")
    if model not in ALLOWED_MODELS:
        return web.json_response({"error": "model is not allowed"}, status=400)
    if not isinstance(messages, list) or not messages:
        return web.json_response({"error": "messages must be a non-empty array"}, status=400)
    try:
        image_bytes = sum(_image_bytes(m.get("content")) for m in messages if isinstance(m, dict))
    except ValueError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    if image_bytes > MAX_IMAGE_BYTES:
        return web.json_response({"error": "image payload too large"}, status=413)
    log["has_image"] = image_bytes > 0

    if not API_KEY:
        return web.json_response({"error": "server is not configured"}, status=503)

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv("CARDIO_HTTP_REFERER", "https://portal.motionfy.app"),
        "X-Title": os.getenv("CARDIO_X_TITLE", "Motionfy Cardio"),
    }
    timeout = aiohttp.ClientTimeout(total=int(os.getenv("CARDIO_UPSTREAM_TIMEOUT_SEC", "90")))
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(OPENROUTER_URL, headers=headers, json=body) as upstream:
                raw = await upstream.read()
                content_type = upstream.headers.get("Content-Type", "application/json")
                log["status"] = upstream.status
                log["latency_ms"] = round((time.monotonic() - started) * 1000)
                _logs.append(log)
                return web.Response(body=raw, status=upstream.status, content_type=content_type.split(";", 1)[0])
    except asyncio.TimeoutError:
        return web.json_response({"error": "upstream timeout"}, status=504)
    except aiohttp.ClientError:
        return web.json_response({"error": "upstream unavailable"}, status=502)


def create_app() -> web.Application:
    app = web.Application(client_max_size=MAX_BODY_BYTES)
    app.router.add_get("/", admin_page)
    app.router.add_get("/health", health)
    app.router.add_get("/admin/logs", admin_logs)
    app.router.add_post("/v1/ai/chat", chat)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host=HOST, port=PORT, print=None)
