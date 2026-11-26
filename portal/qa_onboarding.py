#!/usr/bin/env python3
"""End-to-end check of onboarding's trial generation, the way the app walks it.

Reads the live onboarding set, takes the preset the funnel points at, posts the
preloaded photo exactly as the app would, and asserts the answer came from the cache:
free, fast, and the files fakecache.py says are registered for that pair.

  ./qa_onboarding.py                 check the default set
  ./qa_onboarding.py --set <id>      another set
  ./qa_onboarding.py --photo <path>  another preloaded photo
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

DIR = Path(__file__).parent
BASE = "http://127.0.0.1:8899"
UA = "GrokMVP/7 CFNetwork/3860.700.1 Darwin/25.6.0"


def curl(args):
    return subprocess.run(["curl", "-s"] + args, capture_output=True, text=True).stdout


def get(path, admin=False):
    args = [f"{BASE}{path}", "-H", f"User-Agent: {UA}"]
    if admin:  # catalog rows are admin-only; the app gets them from the exported zip
        import base64
        args += ["-H", "Authorization: Basic " +
                 base64.b64encode(b"admin:gpu2026").decode()]
    return json.loads(curl(args))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="default")
    ap.add_argument("--photo", default="showcase/sc_1787142813_266c67.jpg")
    a = ap.parse_args()
    fails = []

    def check(name, ok, detail=""):
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  {detail}" if detail else ""))
        if not ok:
            fails.append(name)

    d = get(f"/api/onboarding/sets/{a.set}")
    s = d.get("set") or d
    tg = (s.get("funnel") or {}).get("trial_generation") or {}
    preset_id, flow = tg.get("preset_id", ""), tg.get("flow", "")
    print(f"onboarding/{a.set}: preset={preset_id} flow={flow} enabled={tg.get('enabled')}\n")
    check("trial generation enabled", bool(tg.get("enabled")))
    check("funnel names a preset", bool(preset_id))

    # The preset row drives the prompts for app requests; send what the catalog ships.
    row = get(f"/api/showcase/{preset_id}", admin=True) if preset_id else {}
    row = row.get("item") or row
    check("preset exists in the catalog", bool(row.get("id")), f"{row.get('name', '—')}")

    cache = json.loads((DIR / "fake_cache.json").read_text())
    entry = next((p.get("presets", {}).get(preset_id)
                  for p in cache.values() if p.get("enabled", True)), None)
    check("preset is cached for a registered photo", bool(entry),
          f"{(entry or {}).get('outputs')}")

    fields = {
        "template_id": row.get("template_id", ""),
        "preset_id": f"catalog_{preset_id}",
        "image_prompt_positive": row.get("image_prompt_positive") or "",
        "image_prompt_negative": row.get("image_prompt_negative") or "",
    }
    if (row.get("type") or "") == "video":
        fields["video_prompt_positive"] = row.get("video_prompt_positive") or ""
        fields["video_prompt_negative"] = row.get("video_prompt_negative") or ""
    args = ["-X", "POST", f"{BASE}/api/showcase/generate", "-H", f"User-Agent: {UA}",
            "-F", f"image=@{a.photo}"]
    for k, v in fields.items():
        args += ["-F", f"{k}={v}"]
    t0 = time.time()
    job_id = json.loads(curl(args))["job_id"]
    print(f"\nposted like the app: {job_id}")

    job, statuses = {}, []
    while time.time() - t0 < 300:
        job = get(f"/api/jobs/{job_id}")
        if job.get("status") not in statuses:
            statuses.append(job.get("status"))
        if job.get("status") in ("done", "error"):
            break
        time.sleep(0.5)
    took = round(time.time() - t0, 1)
    print(f"{statuses} in {took}s\n")

    check("job finished", job.get("status") == "done", str(job.get("error") or ""))
    check("funnel flow matches what the job actually is",
          flow == job.get("type"), f"funnel {flow} vs job {job.get('type')}")
    check("statuses the app polls through", statuses == ["queued", "generating", "done"],
          str(statuses))
    check("free", job.get("cost_usd") == 0, f"${job.get('cost_usd')}")
    check("answered from cache, not generated", took < 30, f"{took}s")
    outputs = (job.get("result") or {}).get("outputs", [])
    check("served the registered files", outputs == (entry or {}).get("outputs"),
          f"{outputs} vs {(entry or {}).get('outputs')}")
    check("no internal keys leaked to the client",
          not ({"fake", "image_sha256_label"} & set(job)), str(sorted(set(job))))
    for o in outputs:
        code = curl(["-o", "/dev/null", "-w", "%{http_code}", f"{BASE}{o}"])
        check(f"output reachable: {o}", code == "200", code)

    print("=" * 60)
    print("ALL CHECKS PASSED" if not fails else f"FAILED: {', '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
