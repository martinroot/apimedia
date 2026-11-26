#!/usr/bin/env python3
"""Parse all portal JSON/HTML/JS/PY files for media references and download them
from the live old domain into ./showcase/. Dedupes, tracks failures."""
import json, re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "showcase"
SRC = "https://portal.motionfy.app"
OUT.mkdir(exist_ok=True)

EXTS = ("jpg", "jpeg", "png", "gif", "webp", "mp4", "webm", "mov", "mp3", "m4a", "svg")
REF_ABS = re.compile(r"/showcase/([A-Za-z0-9._/\-]+\.(?:%s))" % "|".join(EXTS), re.I)
REF_REL = re.compile(r"(?<![\w/.\-])([A-Za-z0-9._\-]+\.(?:%s))(?![\w.\-/])" % "|".join(EXTS), re.I)

refs = {}
for f in ROOT.rglob("*"):
    if not f.is_file():
        continue
    rel = f.relative_to(ROOT).as_posix()
    if rel.startswith((".venv", "showcase/", "__pycache__")) or rel == Path(__file__).name:
        continue
    if f.suffix.lower() not in (".json", ".jsonl", ".html", ".js", ".py", ".md", ".txt"):
        continue
    try:
        text = f.read_text(errors="ignore")
    except Exception:
        continue
    for m in REF_ABS.findall(text):
        refs.setdefault("showcase/" + m, rel)
    if f.suffix.lower() in (".json", ".jsonl"):
        for m in REF_REL.findall(text):
            refs.setdefault("showcase/" + m, rel)

urls = sorted(refs)
print(f"Found {len(urls)} unique media references")

ok, fail, skipped = [], [], []
with (OUT / "_fetch_report.json").open("w") as rep:
    for i, rel in enumerate(urls, 1):
        dst = OUT / Path(rel).name
        url = f"{SRC}/{rel}"
        if dst.exists() and dst.stat().st_size > 0:
            skipped.append(rel)
            continue
        try:
            req = Request(url, headers={"User-Agent": "portal-restore/1.0"})
            data = urlopen(req, timeout=30).read()
            if data[:2] == b"\xff\xd8" or data[:8].startswith(b"\x89PNG") or data[:6].startswith(b"GIF") \
               or b"ftyp" in data[:16] or data[:4] == b"RIFF":
                dst.write_bytes(data)
                ok.append((rel, len(data)))
            else:
                fail.append((rel, "not-media", len(data)))
        except Exception as e:
            fail.append((rel, str(e)[:80], 0))
        if i % 25 == 0:
            print(f"  {i}/{len(urls)} done (ok={len(ok)}, fail={len(fail)})")

    json.dump({"ok": ok, "failed": [{"path": p, "why": w} for p, w, _ in fail],
               "skipped_existing": skipped}, rep, indent=1)

print(f"DONE: downloaded={len(ok)} skipped(existing)={len(skipped)} failed={len(fail)}")
if fail:
    print("Failures (path | reason):")
    for p, w, _ in fail[:40]:
        print(f"  {p} | {w}")
