#!/usr/bin/env python3
"""Generate realistic 'before' source portraits for the 11 empty presets via xAI
text-to-image (grok-imagine-image). Saves each under the filename showcase.json
already expects, so the reference resolves without touching the catalog paths."""
import sys, os, json, asyncio, aiohttp
sys.path.insert(0, '/home/claudeg/portal')
import api
from pathlib import Path

D = '/home/claudeg/portal/showcase'
KEY = os.environ['XAI_API_KEY']
MODEL = os.getenv('XAI_IMAGE_MODEL', 'grok-imagine-image')
cands = json.load(open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/do_gen.json'))


async def gen(sess, prompt):
    payload = {"model": MODEL, "prompt": prompt, "n": 1}
    async with sess.post("https://api.x.ai/v1/images/generations", json=payload,
                         headers={"Authorization": f"Bearer {KEY}"},
                         timeout=aiohttp.ClientTimeout(total=120)) as r:
        body = await r.text()
        if r.status >= 400:
            raise RuntimeError(f"HTTP {r.status}: {body[:150]}")
        d = json.loads(body)
    url = (d.get('data') or [{}])[0].get('url', '')
    if not url:
        raise RuntimeError("no url")
    async with sess.get(url, timeout=aiohttp.ClientTimeout(total=120)) as r:
        return await r.read()


async def main():
    done = []
    async with aiohttp.ClientSession() as sess:
        for c in cands:
            fname = c['need'].split('/')[-1]
            dst = Path(D) / fname
            try:
                blob = await gen(sess, c['prompt'])
                dst.write_bytes(blob)
                api._xai_resize_image(dst)   # normalize to 496x880
                from PIL import Image
                with Image.open(dst) as im:
                    sz = im.size
                done.append((c['name'], fname, dst.stat().st_size, f"{sz[0]}x{sz[1]}"))
                print(f"  ✓ {c['name']:22} -> {fname} {sz[0]}x{sz[1]} {dst.stat().st_size//1024}KB", flush=True)
            except Exception as e:
                print(f"  ✗ {c['name']}: {type(e).__name__}: {str(e)[:120]}", flush=True)
    json.dump(done, open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/do_done.json', 'w'))
    print(f"\nсгенерировано: {len(done)}/{len(cands)}", flush=True)

asyncio.run(main())
