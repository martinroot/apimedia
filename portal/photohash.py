#!/usr/bin/env python3
"""Read and label the uploaded-photo fingerprints the API records.

Onboarding is moving to preloaded stock photos for the trial generation: instead of
uploading, the user picks one we ship, and the server should answer from cache. The
only handle on "is this our file" is the bytes, so every upload is hashed into
photo_hashes.json. This tool is how we find the preloaded ones and name them, before
any caching is wired up.

  ./photohash.py                 hashes by upload count
  ./photohash.py -n 50           more rows
  ./photohash.py --label <sha> "onboarding girl 1"
  ./photohash.py --job <job_id>  which hash a generation used
"""
import argparse
import json
import time
from pathlib import Path

REG = Path(__file__).parent / "photo_hashes.json"


def load():
    return json.loads(REG.read_text()) if REG.exists() else {}


def save(reg):
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1))


def ago(ts):
    if not ts:
        return "—"
    d = time.time() - ts
    for div, unit in ((86400, "d"), (3600, "h"), (60, "m")):
        if d >= div:
            return f"{int(d // div)}{unit} ago"
    return "just now"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=25)
    ap.add_argument("--label", nargs=2, metavar=("SHA", "NAME"))
    ap.add_argument("--job", metavar="JOB_ID")
    a = ap.parse_args()

    reg = load()
    if a.label:
        sha, name = a.label
        matches = [k for k in reg if k.startswith(sha)]
        if len(matches) != 1:
            print(f"{'no' if not matches else len(matches)} hashes start with {sha}")
            return
        reg[matches[0]]["label"] = name
        save(reg)
        print(f"{matches[0][:16]} labelled {name!r}")
        return

    if a.job:
        for sha, rec in reg.items():
            if a.job in (rec.get("first_job"), rec.get("last_job")):
                print(sha, json.dumps(rec, ensure_ascii=False))
                return
        print(f"no hash recorded for {a.job}")
        return

    if not reg:
        print("no uploads recorded yet")
        return
    rows = sorted(reg.items(), key=lambda kv: kv[1].get("count", 0), reverse=True)
    print(f"{'sha256 (16)':<18}{'uploads':>8}  {'last':<12}{'sources':<16}label")
    for sha, rec in rows[:a.n]:
        print(f"{sha[:16]:<18}{rec.get('count', 0):>8}  {ago(rec.get('last_seen')):<12}"
              f"{','.join(rec.get('sources', [])):<16}{rec.get('label', '')}")
    print(f"\n{len(reg)} distinct photos, {sum(r.get('count', 0) for r in reg.values())} uploads")


if __name__ == "__main__":
    main()
