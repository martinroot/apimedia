#!/usr/bin/env python3
"""Читать ad_config_log.jsonl — что приложение шлёт в /api/ios/public/ad-config.

Нужен на период отладки связки Adjust → портал: видно, какие параметры реально
приходят из SDK, кладёт ли он в adgroup имя или id, и по чему сервер сопоставил
адсет.

  ./adlog.py                 последние 20 вызовов
  ./adlog.py -n 100          больше строк
  ./adlog.py --unmatched     только те, для которых привязки не нашлось
  ./adlog.py --params        какие параметры вообще присылает клиент, со счётчиками
  ./adlog.py --show <n>      полная запись целиком
"""
import argparse
import collections
import json
from pathlib import Path

LOG = Path(__file__).parent / "ad_config_log.jsonl"


def load():
    rows = []
    for name in ("ad_config_log.jsonl.1", "ad_config_log.jsonl"):
        p = LOG.parent / name
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--unmatched", action="store_true")
    ap.add_argument("--params", action="store_true")
    ap.add_argument("--show", type=int, metavar="N", help="индекс записи с конца, 1 = последняя")
    a = ap.parse_args()

    rows = load()
    if not rows:
        print("Лог пуст — приложение сюда ещё не приходило.")
        return

    if a.show:
        print(json.dumps(rows[-a.show], ensure_ascii=False, indent=1))
        return

    if a.params:
        keys = collections.Counter()
        values = collections.defaultdict(collections.Counter)
        for r in rows:
            for k, v in (r.get("query") or {}).items():
                keys[k] += 1
                values[k][v or "<пусто>"] += 1
        print(f"{len(rows)} вызовов, параметры:\n")
        for k, n in keys.most_common():
            top = ", ".join(f"{v}×{c}" for v, c in values[k].most_common(4))
            print(f"  {k:<16} в {n} запросах   {top}")
        by = collections.Counter(r.get("matched_by") or "—" for r in rows)
        print("\nсопоставление:", ", ".join(f"{k} — {v}" for k, v in by.most_common()))
        return

    sel = [r for r in rows if not r.get("answer", {}).get("matched")] if a.unmatched else rows
    for r in sel[-a.n:]:
        ans = r.get("answer") or {}
        q = " ".join(f"{k}={v!r}" for k, v in (r.get("query") or {}).items()) or "—"
        print(f"{r.get('ts_str')}  {r.get('matched_by','—'):<11} {q}")
        print(f"{'':<21}→ онбординг {ans.get('onboarding_set_id') or '—'}, "
              f"буст {ans.get('boost_section_id') or '—'}   "
              f"{(r.get('ua') or '')[:34]}  {r.get('ip','')}")
    print(f"\nвсего в логе: {len(rows)}" + (f", без привязки: {len(sel)}" if a.unmatched else ""))


if __name__ == "__main__":
    main()
