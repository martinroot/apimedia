#!/usr/bin/env python3
"""Run the correct generation flow for each of the 11 revived presets, drop the
results into showcase.json in place, rebuild split previews, and fire a Telegram
before/after (or result) message per preset via the app's own tg_notify_result."""
import sys, os, json, asyncio, time
sys.path.insert(0, '/home/claudeg/portal')
import api
from pathlib import Path

D = '/home/claudeg/portal/showcase'
api.showcase.extend(api.load_showcase())
plan = json.load(open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/gen_plan.json'))
raw = json.load(open('/home/claudeg/portal/showcase.json'))
sc_map = {x.get('id'): x for x in raw}


def full(u): return D + u[len('/showcase'):]
def ex(u): return bool(u) and isinstance(u, str) and u.startswith('/showcase/') and os.path.exists(full(u))


async def notify(s, src_rel, result_rels, method="grok"):
    job = {
        "status": "done", "type": s.get("type") or "img2img",
        "preset_id": s.get("id"), "template_id": s.get("id"),
        "generation_sec": s.get("_gen_sec", 0), "cost_usd": s.get("_cost", 0.0),
        "_ip": "", "name": s.get("name"),
    }
    src_files = [full(src_rel)] if src_rel and ex(src_rel) else []
    res_files = [full(r) for r in result_rels if ex(r)]
    await api.tg_notify_result(job, src_files, res_files, method=method)


def rebuild_split(s):
    sp = s.get('split_preview')
    if sp and not ex(sp) and ex(s.get('source_image')) and ex(s.get('generated_image')):
        try:
            api.make_split_preview(Path(full(s['source_image'])), Path(full(s['generated_image'])), Path(full(sp)))
        except Exception:
            pass


async def do_img2img(s):
    t0 = time.time()
    r = await api.xai_flow_img2img(Path(full(s['source_image'])), s.get('image_prompt_positive') or '')
    s['generated_image'] = r['generated_image']
    s['_gen_sec'] = round(time.time() - t0, 1); s['_cost'] = r.get('cost_usd', 0.02)
    rebuild_split(s)
    await notify(s, s.get('source_image'), [s['generated_image']])
    return s['generated_image']


async def do_video(s):
    t0 = time.time()
    r = await api.xai_flow_video(Path(full(s['source_image'])),
                                 s.get('image_prompt_positive') or '', s.get('video_prompt_positive') or '')
    s['generated_image'] = r['generated_image']
    s['video_url'] = r['video_url']
    s['_gen_sec'] = round(time.time() - t0, 1); s['_cost'] = r.get('cost_usd', 0.32)
    rebuild_split(s)
    await notify(s, s.get('source_image'), [s['generated_image'], s['video_url']])
    return s['video_url']


async def do_dual(s):
    import uuid
    t0 = time.time()
    prompt = s.get('prompt') or s.get('image_prompt_positive') or s.get('description') or ''
    out = Path(D) / f"xai_result_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
    await api.xai_2img_to_image([Path(full(s['image1'])), Path(full(s['image2']))], out, prompt)
    api._xai_resize_image(out)
    s['result_image'] = f"/showcase/{out.name}"
    s['_gen_sec'] = round(time.time() - t0, 1); s['_cost'] = 0.02
    await notify(s, s.get('image1'), [s['image2'], s['result_image']])
    return s['result_image']


async def main():
    done = []
    for p in plan:
        s = sc_map[p['id']]
        try:
            if p['flow'] == 'img2img':
                out = await do_img2img(s)
            elif p['flow'] == 'video':
                out = await do_video(s)
            else:
                out = await do_dual(s)
            done.append((p['name'], p['flow'], out))
            print(f"  ✓ {p['name']:22} {p['flow']:8} -> {out.split('/')[-1]}", flush=True)
        except Exception as e:
            print(f"  ✗ {p['name']:22} {p['flow']:8}: {type(e).__name__}: {str(e)[:120]}", flush=True)
        # persist after each so a crash doesn't lose progress
        clean = json.loads(json.dumps(raw))
        for x in clean:
            x.pop('_gen_sec', None); x.pop('_cost', None)
        json.dump(clean, open('/home/claudeg/portal/showcase.json', 'w'), ensure_ascii=False, indent=2)
    json.dump(done, open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/allflow_done.json', 'w'))
    print(f"\nготово: {len(done)}/{len(plan)}", flush=True)

asyncio.run(main())
