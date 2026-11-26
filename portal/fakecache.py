#!/usr/bin/env python3
"""Register the onboarding preloaded photos that get a faked generation.

Onboarding ships stock photos, so its trial generation is the same picture through the
same preset every time. A photo listed here is never generated for real twice: the
first real result is cached, and every later request for the same (photo, preset) pair
sleeps FAKE_GEN_DELAY_SEC and gets those files back — cost 0, and the Telegram message
is prefixed -=FAKE GENERATE=-. Nothing else is ever cached: a user's own upload can
never match, because only hashes added here are looked up.

  ./fakecache.py                     what is registered and what is cached
  ./fakecache.py --add <sha> "name"  register a photo (next real result fills the cache)
  ./fakecache.py --seed <job_id>     register that job's photo AND cache its result
  ./fakecache.py --on/--off <sha>    resume / suspend faking for a photo
  ./fakecache.py --refresh <sha> <preset_id>   re-capture on the next real generation
  ./fakecache.py --drop <sha> [preset_id]      forget a cached result, or the photo
"""
import argparse
import json
import time
from pathlib import Path

DIR = Path(__file__).parent
CACHE = DIR / "fake_cache.json"
HASHES = DIR / "photo_hashes.json"
STATS = DIR / "generation_stats.json"


def load(p):
    return json.loads(p.read_text()) if p.exists() else {}


def save(reg):
    CACHE.write_text(json.dumps(reg, ensure_ascii=False, indent=1))


def resolve(reg, prefix, extra=()):
    """Full key from a hash prefix — matches registered keys first, then any known hash."""
    pools = [reg] + [dict.fromkeys(x) for x in extra]
    for pool in pools:
        hits = [k for k in pool if k.startswith(prefix)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise SystemExit(f"{len(hits)} hashes start with {prefix}")
    raise SystemExit(f"no hash starts with {prefix}")


def job_result(job_id):
    """(preset_id, outputs, type) for a finished job, from MySQL or generation_stats."""
    preset_id, outputs, jtype = "", [], ""
    try:
        import subprocess
        q = ("select preset_id, type, preview, grok_response from generations "
             f"where job_id='{job_id}'")
        out = subprocess.run(["mysql", "-umotionfy", "-pmotionfy2026", "motionfy",
                              "-N", "-B", "-e", q],
                             capture_output=True, text=True).stdout.strip()
        if out:
            preset_id, jtype, preview, grok = (out.split("\t") + ["", "", "", ""])[:4]
            try:
                outputs = [o for o in json.loads(grok).get("outputs", []) if o]
            except Exception:
                outputs = []
            if not outputs and preview:
                outputs = [preview]
    except Exception:
        pass
    if not outputs:
        for rec in load(STATS) or []:
            if rec.get("job_id") == job_id:
                preset_id = preset_id or rec.get("preset_id", "")
                jtype = jtype or rec.get("type", "")
                if rec.get("preview"):
                    outputs = [rec["preview"]]
    return preset_id, outputs, jtype


def job_hash(job_id):
    """The photo sha of a job, from MySQL — photo_hashes.json only keeps first/last."""
    import subprocess
    q = ("select concat(image_sha256, if(image2_sha256 is null or image2_sha256='', "
         f"'', concat('+', image2_sha256))) from generations where job_id='{job_id}'")
    out = subprocess.run(["mysql", "-umotionfy", "-pmotionfy2026", "motionfy",
                          "-N", "-B", "-e", q], capture_output=True, text=True).stdout.strip()
    return out if out and out != "NULL" else ""


def ago(ts):
    if not ts:
        return "never"
    d = time.time() - ts
    for div, unit in ((86400, "d"), (3600, "h"), (60, "m")):
        if d >= div:
            return f"{int(d // div)}{unit} ago"
    return "just now"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", nargs=2, metavar=("SHA", "NAME"))
    ap.add_argument("--seed", metavar="JOB_ID")
    ap.add_argument("--on", metavar="SHA")
    ap.add_argument("--off", metavar="SHA")
    ap.add_argument("--refresh", nargs=2, metavar=("SHA", "PRESET"))
    ap.add_argument("--drop", nargs="+", metavar="SHA [PRESET]")
    a = ap.parse_args()

    reg = load(CACHE)
    hashes = load(HASHES)

    if a.add:
        sha, name = a.add
        key = resolve(reg, sha, extra=[hashes])
        photo = reg.setdefault(key, {"label": "", "enabled": True, "presets": {}})
        photo["label"] = name
        photo["enabled"] = True
        save(reg)
        print(f"{key[:16]} registered as {name!r} — the next real result gets cached")
        return

    if a.seed:
        preset_id, outputs, jtype = job_result(a.seed)
        if not outputs:
            raise SystemExit(f"no result found for job {a.seed}")
        rec = job_hash(a.seed) or next(
            (h for h, v in hashes.items()
             if a.seed in (v.get("first_job"), v.get("last_job"))), "")
        if not rec:
            raise SystemExit(f"job {a.seed} has no photo hash on record")
        missing = [o for o in outputs if not (DIR / "showcase" / Path(o).name).exists()]
        if missing:
            raise SystemExit(f"result files gone: {', '.join(missing)}")
        photo = reg.setdefault(rec, {"label": hashes[rec].get("label", ""),
                                     "enabled": True, "presets": {}})
        vid = (".mp4", ".mov", ".webm")
        split = DIR / "showcase" / f"{a.seed}_split.jpg"
        photo["presets"][preset_id] = {
            "outputs": outputs,
            "generated_image": next((o for o in outputs if not o.endswith(vid)), ""),
            "video_url": next((o for o in outputs if o.endswith(vid)), ""),
            "split_preview": f"/showcase/{split.name}" if split.exists() else "",
            "type": jtype, "job_id": a.seed, "cached_at": time.time(), "served": 0,
        }
        save(reg)
        print(f"{rec[:16]} + {preset_id} -> {', '.join(outputs)}")
        return

    if a.on or a.off:
        key = resolve(reg, a.on or a.off)
        reg[key]["enabled"] = bool(a.on)
        save(reg)
        print(f"{key[:16]} faking {'on' if a.on else 'off'}")
        return

    if a.refresh:
        key = resolve(reg, a.refresh[0])
        entry = reg[key].get("presets", {}).get(a.refresh[1])
        if not entry:
            raise SystemExit(f"{a.refresh[1]} is not cached for {key[:16]}")
        entry["refresh"] = True
        save(reg)
        print(f"{key[:16]} + {a.refresh[1]} will re-capture on the next real generation")
        return

    if a.drop:
        key = resolve(reg, a.drop[0])
        if len(a.drop) > 1:
            reg[key].get("presets", {}).pop(a.drop[1], None)
            print(f"dropped {a.drop[1]} from {key[:16]}")
        else:
            reg.pop(key, None)
            print(f"dropped {key[:16]}")
        save(reg)
        return

    if not reg:
        print("nothing registered — ./fakecache.py --seed <job_id>")
        return
    for key, photo in reg.items():
        state = "on" if photo.get("enabled", True) else "OFF"
        print(f"{key[:16]}  [{state}]  {photo.get('label') or '—'}")
        presets = photo.get("presets") or {}
        if not presets:
            print("    (no cached result yet — waiting for the first real generation)")
        for pid, e in presets.items():
            print(f"    {pid}  {e.get('type', '')}  served {e.get('served', 0)}× "
                  f"(last {ago(e.get('last_served'))})  {', '.join(e.get('outputs', []))}")


if __name__ == "__main__":
    main()
