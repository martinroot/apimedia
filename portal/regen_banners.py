#!/usr/bin/env python3
"""Regenerate the 6 main GIF banners from full-res catalog stills.

For each banner: full-res "after" (generated_image) -> xAI Stage-2 video (496x880)
-> GIF at 900x730 with a 10% top crop -> gifsicle compression. Updates showcase.json
video_url to the new clip. Abs Boost is already done; this finishes it + the other 5.
"""
import sys, os, json, asyncio, time, uuid, shutil, subprocess
sys.path.insert(0, '/home/claudeg/portal')
import api
from pathlib import Path

D = '/home/claudeg/portal/showcase'
api.showcase.extend(api.load_showcase())
BANNERS = ['sc-1775470805375', 'sc-1774016489786', 'sc-1774607983345',
           'sc-1774007431109', 'sc-1773949326298', 'sc-1777037542-f52f28']
# Abs Boost video already generated; reuse it instead of paying again
ABS_DONE = '/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/vidpilot/absboost_vid.mp4'


def compress(gif_path):
    tmp = str(gif_path) + '.opt'
    r = subprocess.run(['gifsicle', '-O3', '--lossy=100', '--colors', '100',
                        str(gif_path), '-o', tmp], capture_output=True, timeout=180)
    if r.returncode == 0 and os.path.exists(tmp):
        os.replace(tmp, gif_path)


async def one(sc_map, bid):
    s = sc_map.get(bid)
    if not s:
        print(f"  {bid}: нет в каталоге", flush=True); return None
    name = s.get('name')
    after = D + s['generated_image'][len('/showcase'):]
    vprompt = s.get('video_prompt_positive') or s.get('image_prompt_positive') or ''
    ts, uid = int(time.time()), uuid.uuid4().hex[:6]
    newvid_name = f"banner_hq_{bid}_{ts}_{uid}.mp4"
    newvid = Path(D) / newvid_name
    try:
        if bid == 'sc-1773949326298' and os.path.exists(ABS_DONE):
            shutil.copy(ABS_DONE, newvid)          # already generated, don't re-bill
            print(f"  {name}: видео переиспользовано", flush=True)
        else:
            el, _ = await api.xai_1img_to_video(Path(after), newvid, vprompt)
            api._xai_resize_video(newvid)
            print(f"  {name}: видео {el:.0f}с", flush=True)
        # GIF from the fresh clip
        item = dict(s); item['video_url'] = f"/showcase/{newvid_name}"
        gif = api.make_gif_for_item(item, top_pct=10)
        compress(gif)
        # persist the new clip reference
        s['video_url'] = f"/showcase/{newvid_name}"
        print(f"  {name}: gif {gif.stat().st_size//1024}KB ✓", flush=True)
        return (name, newvid_name, gif.stat().st_size)
    except Exception as e:
        print(f"  {name}: ОШИБКА {type(e).__name__}: {str(e)[:140]}", flush=True)
        return None


async def main():
    raw = json.load(open('/home/claudeg/portal/showcase.json'))
    sc_map = {x.get('id'): x for x in raw}
    done = []
    for bid in BANNERS:
        r = await one(sc_map, bid)
        if r: done.append(r)
    json.dump(raw, open('/home/claudeg/portal/showcase.json', 'w'), ensure_ascii=False, indent=2)
    print(f"\nготово: {len(done)}/{len(BANNERS)}, showcase.json обновлён", flush=True)
    json.dump(done, open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/banners_done.json', 'w'))

asyncio.run(main())
