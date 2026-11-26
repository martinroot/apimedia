#!/usr/bin/env python3
"""Generate the missing 'after'/'result' stills for presets that still have their
inputs. img2img: source_image + image prompt -> generated_image. dual: image1 +
image2 -> result_image. Updates showcase.json and rebuilds split previews where
both halves now exist. Videos are out of scope here."""
import sys, os, json, asyncio, time, uuid
sys.path.insert(0, '/home/claudeg/portal')
import api
from pathlib import Path

D = '/home/claudeg/portal/showcase'
api.showcase.extend(api.load_showcase())
cand = json.load(open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/gen_candidates.json'))
raw = json.load(open('/home/claudeg/portal/showcase.json'))
sc_map = {x.get('id'): x for x in raw}


def full(u): return D + u[len('/showcase'):]
def ex(u): return bool(u) and isinstance(u, str) and u.startswith('/showcase/') and os.path.exists(full(u))


async def gen_img2img(name, tid):
    s = sc_map[tid]
    src = Path(full(s['source_image']))
    prompt = s.get('image_prompt_positive') or ''
    r = await api.xai_flow_img2img(src, prompt)
    s['generated_image'] = r['generated_image']
    return r['generated_image']


async def gen_dual(name, tid):
    s = sc_map[tid]
    imgs = [Path(full(s['image1'])), Path(full(s['image2']))]
    prompt = s.get('image_prompt_positive') or s.get('description') or ''
    out = Path(D) / f"xai_result_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
    await api.xai_2img_to_image(imgs, out, prompt)
    api._xai_resize_image(out)
    s['result_image'] = f"/showcase/{out.name}"
    return f"/showcase/{out.name}"


def rebuild_split(tid):
    """If a preset now has both source and generated, (re)build its split preview."""
    s = sc_map[tid]
    sp = s.get('split_preview')
    if not sp or ex(sp):
        return None
    src, gen = s.get('source_image'), s.get('generated_image')
    if ex(src) and ex(gen):
        try:
            api.make_split_preview(Path(full(src)), Path(full(gen)), Path(full(sp)))
            return sp
        except Exception:
            return None
    return None


async def main():
    done = []
    for name, tid, _ in cand['img2img']:
        try:
            g = await gen_img2img(name, tid)
            sp = rebuild_split(tid)
            done.append((name, 'после', g, bool(sp)))
            print(f"  ✓ {name}: после -> {g.split('/')[-1]}" + ("  +сплит" if sp else ""), flush=True)
        except Exception as e:
            print(f"  ✗ {name} (после): {type(e).__name__}: {str(e)[:130]}", flush=True)
    for name, tid, _ in cand['dual']:
        try:
            g = await gen_dual(name, tid)
            done.append((name, 'результат', g, False))
            print(f"  ✓ {name}: результат -> {g.split('/')[-1]}", flush=True)
        except Exception as e:
            print(f"  ✗ {name} (результат): {type(e).__name__}: {str(e)[:130]}", flush=True)
    json.dump(raw, open('/home/claudeg/portal/showcase.json', 'w'), ensure_ascii=False, indent=2)
    json.dump(done, open('/tmp/claude-1000/-home-claudeg/4a9f6ae5-8adc-4f6e-b558-9d2f26a7f27e/scratchpad/gen_done.json', 'w'))
    print(f"\nготово: {len(done)} сгенерировано, showcase.json обновлён", flush=True)

asyncio.run(main())
