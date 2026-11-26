#!/usr/bin/env python3
"""Read raw_requests.jsonl — the untruncated log of what clients post to the
generate endpoints.

Exists to answer one question while the app release is pending: when does the app
start sending preset_id, and does the video prompt stop being a copy of the image
prompt?

  ./rawlog.py                      last 20 requests, one line each
  ./rawlog.py -n 100 -s ios        last 100 from the app only
  ./rawlog.py --with-preset        only requests that carried a client preset_id
  ./rawlog.py --dup-prompt         only requests where video prompt == image prompt
  ./rawlog.py --show <job_id>      full entry, prompts included
  ./rawlog.py --stats              how many app requests send preset_id / duplicate prompts
"""
import argparse
import json
from pathlib import Path

LOG = Path(__file__).parent / "raw_requests.jsonl"


def load():
    out = []
    for name in (LOG.name + ".1", LOG.name):
        p = LOG.parent / name
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def line(e):
    lens = e.get("field_lens", {})
    return (f"{e['ts_str']}  {e['job_id']:<26} {e.get('source',''):<6} {e.get('type',''):<8} "
            f"preset={e.get('client_preset_id') or '—':<22} "
            f"resolved={e.get('resolved_preset_id') or '—':<22} "
            f"match={e.get('preset_match') or '—':<18} "
            f"vp={e.get('video_prompt_source','')}"
            f"{' DUP' if e.get('video_equals_image') else ''} "
            f"img={lens.get('image_prompt_positive', 0)} vid={lens.get('video_prompt_positive', 0)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("-s", "--source", help="ios | portal")
    ap.add_argument("--with-preset", action="store_true")
    ap.add_argument("--no-preset", action="store_true")
    ap.add_argument("--dup-prompt", action="store_true")
    ap.add_argument("--show", metavar="JOB_ID")
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()

    rows = load()
    if a.show:
        for e in rows:
            if e["job_id"] == a.show:
                print(json.dumps(e, ensure_ascii=False, indent=2))
                return
        print(f"not found: {a.show}")
        return

    if a.source:
        rows = [e for e in rows if e.get("source") == a.source]
    if a.with_preset:
        rows = [e for e in rows if e.get("client_preset_id")]
    if a.no_preset:
        rows = [e for e in rows if not e.get("client_preset_id")]
    if a.dup_prompt:
        rows = [e for e in rows if e.get("video_equals_image")]

    if a.stats:
        ios = [e for e in rows if e.get("source") == "ios"]
        vid = [e for e in ios if e.get("type") == "video"]
        print(f"total={len(rows)}  ios={len(ios)}  ios video={len(vid)}")
        print(f"ios with client preset_id: {sum(1 for e in ios if e.get('client_preset_id'))}/{len(ios)}")
        print(f"ios video with duplicated prompt: {sum(1 for e in vid if e.get('video_equals_image'))}/{len(vid)}")
        print(f"ios video where server substituted from db: "
              f"{sum(1 for e in vid if e.get('video_prompt_source') == 'db')}/{len(vid)}")
        # Match coverage — the number the preset_id release has to drive to 100%.
        builds = {}
        for e in ios:
            b = (e.get("ua", "").split(" ")[0] or "?")
            d = builds.setdefault(b, {"n": 0, "sent": 0, "hit": 0, "applied": 0, "fallback": 0})
            d["n"] += 1
            if e.get("client_preset_id"):
                d["sent"] += 1
                dbg = e.get("preset_debug") or {}
                if dbg.get("hit_normalized") or e.get("resolved_preset_id"):
                    d["hit"] += 1
                if (e.get("preset_applied") or {}).get("replaced"):
                    d["applied"] += 1
            else:
                d["fallback"] += 1
        print("match coverage by app build:")
        for b, d in sorted(builds.items()):
            pct = (100.0 * d["hit"] / d["sent"]) if d["sent"] else 0.0
            print(f"  {b:<12} requests={d['n']:<4} sent preset_id={d['sent']:<4} "
                  f"resolved={d['hit']:<4} ({pct:.0f}%)  prompts rewritten={d['applied']:<4} "
                  f"fallback={d['fallback']}")
        if ios:
            print("last app UA:", ios[-1].get("ua", ""))
        return

    for e in rows[-a.n:]:
        print(line(e))


if __name__ == "__main__":
    main()
