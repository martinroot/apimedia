#!/usr/bin/env python3
"""QA: prove a faked generation is indistinguishable from a real one to the iOS app.

Replays a REAL recorded app request out of raw_requests.jsonl twice — once with the
registered onboarding photo (served from fake_cache.json) and once with an unregistered
photo (generated for real) — polls both exactly like the app does, and diffs everything
the client can observe: submit response, every polled body, the status sequence, the
final key set and value types, and the result file itself.

  ./qa_fake.py                          replay the default recorded request
  ./qa_fake.py --job <job_id>           replay a different recorded request
  ./qa_fake.py --compare-with <job_id>  diff against a real job that already ran
                                        (still in memory) instead of paying for a new one
  ./qa_fake.py --fake-only              skip the paid real leg
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

DIR = Path(__file__).parent
RAW = DIR / "raw_requests.jsonl"
BASE = "http://127.0.0.1:8899"

# job_id, file names and timings are unique per run by definition; everything else the
# app can see must match between a real and a faked generation.
VOLATILE = {
    "job_id", "created_at", "source_image", "source_image_original", "result",
    "result_url", "generated_image", "video_url", "split_preview", "generation_sec",
    "total_sec", "worker_boot_sec", "cost_usd", "method", "fake", "gpu", "dph",
    "image_sha256", "image2_sha256", "image_sha256_count", "image2_sha256_count",
    "image_sha256_label", "image2_sha256_label", "_ip", "_ua", "prompts",
}


def curl(args, binary=False):
    r = subprocess.run(["curl", "-s"] + args, capture_output=True)
    return r.stdout if binary else r.stdout.decode(errors="replace")


def recorded(job_id):
    for line in RAW.read_text().splitlines():
        e = json.loads(line)
        if e.get("job_id") == job_id:
            return e
    raise SystemExit(f"{job_id} not in raw_requests.jsonl")


def submit(entry, image, label):
    """Replay the recorded app request with a different photo attached."""
    args = ["-X", "POST", f"{BASE}{entry['endpoint']}",
            "-H", f"User-Agent: {entry['ua']}",
            "-F", f"image=@{image}"]
    for k, v in entry["fields"].items():
        if k in ("source_image", "source_image_original"):
            continue  # server-side paths, the app never sends them
        args += ["-F", f"{k}={v}"]
    body = curl(args)
    print(f"[{label}] POST {entry['endpoint']} -> {body.strip()[:120]}")
    return json.loads(body)


def poll(job_id, ua, label, timeout=300):
    """Poll like the app does, keeping every distinct body."""
    seen, statuses, t0 = [], [], time.time()
    while time.time() - t0 < timeout:
        body = curl([f"{BASE}/api/jobs/{job_id}", "-H", f"User-Agent: {ua}"])
        try:
            d = json.loads(body)
        except Exception:
            print(f"[{label}] unparseable body: {body[:200]}")
            break
        if not seen or d != seen[-1]:
            seen.append(d)
        if d.get("status") not in statuses:
            statuses.append(d.get("status"))
            print(f"[{label}] {time.time() - t0:5.1f}s  {d.get('status')}")
        if d.get("status") in ("done", "error"):
            return d, statuses, seen, round(time.time() - t0, 1)
        time.sleep(0.5)
    raise SystemExit(f"[{label}] timed out")


def media(url, label):
    if not url:
        return {}
    head = curl(["-D", "-", "-o", "/dev/null", f"{BASE}{url}"])
    blob = curl([f"{BASE}{url}"], binary=True)
    info = {
        "http": head.splitlines()[0].strip() if head else "",
        "content_type": next((l.split(":", 1)[1].strip() for l in head.splitlines()
                              if l.lower().startswith("content-type")), ""),
        "bytes": len(blob),
        "jpeg": blob[:3] == b"\xff\xd8\xff",
        "mp4": blob[4:8] == b"ftyp",
    }
    print(f"[{label}] {url} -> {info['http']} {info['content_type']} "
          f"{info['bytes']}B jpeg={info['jpeg']} mp4={info['mp4']}")
    return info


def types(d):
    return {k: type(v).__name__ for k, v in d.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", default="sc-1787142813-e3a849",
                    help="recorded app request to replay")
    ap.add_argument("--fake-image", default="showcase/sc_1787142813_266c67.jpg",
                    help="registered onboarding photo (should be faked)")
    ap.add_argument("--real-image", default="showcase/sc_1787129564_f154b2.jpg",
                    help="unregistered photo (should generate for real, costs money)")
    ap.add_argument("--fake-only", action="store_true")
    ap.add_argument("--compare-with", metavar="JOB_ID",
                    help="a finished real job to diff against, instead of generating one")
    a = ap.parse_args()

    entry = recorded(a.job)
    print(f"replaying {a.job}: {entry['endpoint']} ua={entry['ua']!r} "
          f"fields={list(entry['fields'])}\n")

    fake_sub = submit(entry, a.fake_image, "FAKE")
    fake, fake_statuses, fake_bodies, fake_sec = poll(fake_sub["job_id"], entry["ua"], "FAKE")
    fake_media = media(fake.get("result_url"), "FAKE")
    if a.fake_only:
        print("\n--fake-only: no real leg to compare against")
        print(json.dumps(fake, ensure_ascii=False, indent=1)[:4000])
        return

    print()
    if a.compare_with:
        # A real run of this preset already happened — diff against it rather than pay
        # for another. Only the polled sequence cannot be recovered this way.
        real = json.loads(curl([f"{BASE}/api/jobs/{a.compare_with}",
                                "-H", f"User-Agent: {entry['ua']}"]))
        if real.get("error") == "not found":
            raise SystemExit(f"{a.compare_with} is no longer in memory — restart lost it")
        real_statuses, real_bodies, real_sub = fake_statuses, [real], dict(fake_sub)
        real_sec = real.get("total_sec")
        print(f"[REAL] reusing {a.compare_with} ({real.get('method')}, "
              f"${real.get('cost_usd')}, {real.get('generation_sec')}s) — status sequence not compared")
    else:
        real_sub = submit(entry, a.real_image, "REAL")
        real, real_statuses, real_bodies, real_sec = poll(real_sub["job_id"], entry["ua"], "REAL")
    real_media = media(real.get("result_url"), "REAL")

    print("\n" + "=" * 72)
    fails = []

    def check(name, ok, detail=""):
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  {detail}" if detail else ""))
        if not ok:
            fails.append(name)

    if a.compare_with:
        print("note: submit response and status sequence skipped — reusing a finished job")
    check("submit response keys", set(fake_sub) == set(real_sub),
          f"{sorted(fake_sub)} vs {sorted(real_sub)}")
    check("submit response status", fake_sub.get("status") == real_sub.get("status"),
          f"{fake_sub.get('status')!r} vs {real_sub.get('status')!r}")

    missing = set(real) - set(fake)
    extra = set(fake) - set(real)
    check("no key the real job has is missing when faked", not missing, f"missing={sorted(missing)}")
    print(f"      extra keys when faked: {sorted(extra) or 'none'}")

    ft, rt = types(fake), types(real)
    mismatched = {k: (ft[k], rt[k]) for k in set(ft) & set(rt)
                  if ft[k] != rt[k] and not (fake.get(k) is None or real.get(k) is None)}
    check("value types match", not mismatched, str(mismatched))

    stable = {k for k in set(fake) & set(real) if k not in VOLATILE}
    differing = {k: (fake[k], real[k]) for k in stable if fake[k] != real[k]}
    check("non-volatile values identical", not differing,
          json.dumps({k: v for k, v in differing.items()}, ensure_ascii=False)[:400])

    check("status sequence", fake_statuses == real_statuses,
          f"{fake_statuses} vs {real_statuses}")
    check("result_url present and same extension",
          bool(fake.get("result_url")) and
          Path(fake.get("result_url", "")).suffix == Path(real.get("result_url", "")).suffix,
          f"{fake.get('result_url')} vs {real.get('result_url')}")
    check("result.outputs shape",
          type((fake.get("result") or {}).get("outputs")) ==
          type((real.get("result") or {}).get("outputs")) and
          len((fake.get("result") or {}).get("outputs", [])) ==
          len((real.get("result") or {}).get("outputs", [])),
          f"{(fake.get('result') or {}).get('outputs')} vs {(real.get('result') or {}).get('outputs')}")
    check("media serves the same way",
          fake_media.get("http") == real_media.get("http")
          and fake_media.get("content_type") == real_media.get("content_type")
          and fake_media.get("jpeg") == real_media.get("jpeg"),
          f"{fake_media} vs {real_media}")
    fake_vid = (fake.get("result") or {}).get("outputs", [])
    real_vid = (real.get("result") or {}).get("outputs", [])
    vid_ext = (".mp4", ".mov", ".webm")
    if any(o.endswith(vid_ext) for o in real_vid):
        f_media = media(next((o for o in fake_vid if o.endswith(vid_ext)), ""), "FAKE video")
        r_media = media(next((o for o in real_vid if o.endswith(vid_ext)), ""), "REAL video")
        check("video output served the same way",
              f_media.get("http") == r_media.get("http")
              and f_media.get("content_type") == r_media.get("content_type")
              and f_media.get("mp4") == r_media.get("mp4") is True,
              f"{f_media} vs {r_media}")
        check("video_url key present on both",
              bool(fake.get("video_url")) and bool(real.get("video_url")),
              f"{fake.get('video_url')} vs {real.get('video_url')}")
    check("faked run is free", fake.get("cost_usd") == 0 and (real.get("cost_usd") or 0) > 0,
          f"fake ${fake.get('cost_usd')} vs real ${real.get('cost_usd')}")
    print(f"      wall clock: fake {fake_sec}s, real {real_sec}s")

    print("=" * 72)
    print(("ALL CHECKS PASSED" if not fails else f"FAILED: {', '.join(fails)}"))
    Path("qa_fake_last.json").write_text(json.dumps(
        {"fake": {"final": fake, "bodies": fake_bodies, "statuses": fake_statuses,
                  "sec": fake_sec, "media": fake_media},
         "real": {"final": real, "bodies": real_bodies, "statuses": real_statuses,
                  "sec": real_sec, "media": real_media}}, ensure_ascii=False, indent=1))
    print("full transcript: qa_fake_last.json")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
