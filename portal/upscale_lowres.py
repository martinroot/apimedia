#!/usr/bin/env python3
"""Upscale the 112x200 iOS-export thumbnails back to full size via xAI images/edits.

Originals are copied to showcase_lowres_backup/ before being replaced, and every
finished file is recorded in a state file, so the run is resumable and re-running
never re-bills an image that already succeeded.
"""
import asyncio, base64, json, os, shutil, sys, time
from pathlib import Path

import aiohttp
from PIL import Image

PORTAL = Path("/home/claudeg/portal")
SHOWCASE = PORTAL / "showcase"
BACKUP = PORTAL / "showcase_lowres_backup"
STATE = PORTAL / "upscale_state.json"
LIST = Path("/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/upscale_list.txt")

MODEL = os.getenv("XAI_IMAGE_MODEL", "grok-imagine-image")
KEY = os.environ["XAI_API_KEY"]
CONCURRENCY = 4
PROMPT = (
    "Upscale and restore this low-resolution photo to high resolution. "
    "Preserve the person's identity, face, pose, clothing, colors and background "
    "composition exactly. Only recover sharpness and fine detail. "
    "Do not add, remove or restyle anything."
)


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"done": {}, "failed": {}}


async def one(sess, sem, path, state, lock):
    rel = str(Path(path).relative_to(SHOWCASE))
    if rel in state["done"]:
        return "skip"
    async with sem:
        try:
            src = Path(path)
            uri = "data:image/jpeg;base64," + base64.b64encode(src.read_bytes()).decode()
            payload = {"model": MODEL, "prompt": PROMPT,
                       "image": {"url": uri, "type": "image_url"}, "aspect_ratio": "9:16"}
            async with sess.post("https://api.x.ai/v1/images/edits", json=payload,
                                 headers={"Authorization": f"Bearer {KEY}"},
                                 timeout=aiohttp.ClientTimeout(total=300)) as r:
                body = await r.text()
                if r.status >= 400:
                    raise RuntimeError(f"HTTP {r.status}: {body[:160]}")
                data = json.loads(body)
            arr = data.get("data") or []
            url = str((arr[0] or {}).get("url") or "") if arr else str(data.get("url") or "")
            if not url:
                raise RuntimeError("no url in response")
            # aiohttp's default UA passes; urllib's is rejected by the CDN in front of imgen.x.ai
            async with sess.get(url, timeout=aiohttp.ClientTimeout(total=180)) as r:
                if r.status != 200:
                    raise RuntimeError(f"download HTTP {r.status}")
                blob = await r.read()

            tmp = src.with_suffix(src.suffix + ".new")
            tmp.write_bytes(blob)
            with Image.open(tmp) as im:          # reject anything unreadable
                w, h = im.size
                fmt = im.format
            if w < 400:
                raise RuntimeError(f"result too small: {w}x{h}")
            # keep the on-disk format matching the filename the catalog references
            want = src.suffix.lower().lstrip(".")
            want = {"jpg": "JPEG"}.get(want, want.upper())
            if fmt != want:
                with Image.open(tmp) as im:
                    im.convert("RGB").save(tmp, want)
            if not (BACKUP / rel).exists():
                (BACKUP / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, BACKUP / rel)
            tmp.replace(src)
            async with lock:
                state["done"][rel] = {"size": f"{w}x{h}", "bytes": len(blob)}
                state["failed"].pop(rel, None)
                STATE.write_text(json.dumps(state, indent=1))
            return "ok"
        except Exception as e:
            async with lock:
                state["failed"][rel] = str(e)[:200]
                STATE.write_text(json.dumps(state, indent=1))
            return "fail"


async def main():
    files = [l.strip() for l in LIST.read_text().splitlines() if l.strip()]
    state = load_state()
    todo = [f for f in files if str(Path(f).relative_to(SHOWCASE)) not in state["done"]]
    print(f"всего {len(files)}, уже сделано {len(state['done'])}, к обработке {len(todo)}", flush=True)
    sem = asyncio.Semaphore(CONCURRENCY)
    lock = asyncio.Lock()
    t0 = time.time()
    async with aiohttp.ClientSession() as sess:
        tasks = [one(sess, sem, f, state, lock) for f in todo]
        done = 0
        for fut in asyncio.as_completed(tasks):
            await fut
            done += 1
            if done % 10 == 0 or done == len(todo):
                el = time.time() - t0
                print(f"  {done}/{len(todo)}  ok={len(state['done'])} fail={len(state['failed'])}  "
                      f"{el:.0f}с, ~{el/max(done,1):.1f}с/шт", flush=True)
    print(f"\nГОТОВО: ok={len(state['done'])} fail={len(state['failed'])} за {time.time()-t0:.0f}с")
    if state["failed"]:
        print("ошибки (первые 5):")
        for k, v in list(state["failed"].items())[:5]:
            print(f"  {k}: {v}")


asyncio.run(main())
