"""Fetch + parse the official Weekly Shonen Jump back-number listing (集英社公式, layer 1).

Source: https://www.shonenjump.com/j/backnumber/ loads /j/assets/json/backnumber.json
(robots.txt: `Crawl-delay: 2`, no disallow). One request. Raw JSON is not committed.

  python scripts/fetch/fetch_shueisha_backnumber.py --download
  python scripts/fetch/fetch_shueisha_backnumber.py --from-file PATH   (copy fetched elsewhere)

Parsed output: data/interim/shueisha_backnumber.csv (issue-level facts only: number, combined, release date)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, RAW, REFERENCE, sha256_file, write_csv, write_json  # noqa: E402

URL = "https://www.shonenjump.com/j/assets/json/backnumber.json"
SID = "SHUEISHA_WSJ_BACKNUMBER"
CAP_RE = re.compile(r"(\d{4})年\s*(\d+)(?:・(\d+))?(合併)?(?:特大)?号\s*(\d{1,2})/(\d{1,2})\((.)\)発売")
FIELDS = ["official_id", "issue_year", "issue_number", "combined_partner", "is_combined_label", "release_date",
          "release_weekday", "listing_year", "caption", "parse_status", "source_id"]


def parse(items: list[dict]) -> list[dict]:
    rows = []
    for it in items:
        cap = re.sub(r"<br\s*/?>", " / ", it.get("caption", ""))
        m = CAP_RE.search(cap)
        if not m:
            rows.append({"official_id": it.get("id"), "caption": cap, "parse_status": "unparsed", "source_id": SID,
                         "listing_year": it.get("year")})
            continue
        y, n, partner, gappei, mo, d, wd = m.groups()
        ly = int(it["year"])  # 'year' は発売年（例: 2026年4・5合併号 → year 2025, 12/22発売）
        try:
            rel = dt.date(ly, int(mo), int(d)).isoformat()
            ok = "ok"
        except ValueError:
            rel, ok = None, "bad_date"
        rows.append({"official_id": it.get("id"), "issue_year": int(y), "issue_number": int(n),
                     "combined_partner": int(partner) if partner else None, "is_combined_label": bool(partner),
                     "release_date": rel, "release_weekday": wd, "listing_year": ly, "caption": cap,
                     "parse_status": ok, "source_id": SID})
    rows.sort(key=lambda r: (r.get("issue_year") or 0, r.get("issue_number") or 0))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--download", action="store_true")
    g.add_argument("--from-file", type=Path)
    a = ap.parse_args()
    dest = RAW / "shueisha" / "backnumber.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if a.download:
        req = urllib.request.Request(URL, headers={"User-Agent": "jump-chronicle-fetch/1.0 (+research; single request)"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
    else:
        shutil.copyfile(a.from_file, dest)
    items = json.loads(dest.read_text(encoding="utf-8"))
    rows = parse(items)
    write_csv(INTERIM / "shueisha_backnumber.csv", rows, FIELDS)
    man = REFERENCE / "fetch_manifest_shueisha.json"
    write_json(man, {"source_id": SID, "url": URL, "fetched_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
                     "bytes": dest.stat().st_size, "sha256": sha256_file(dest), "items": len(items),
                     "unparsed": sum(1 for r in rows if r["parse_status"] != "ok"),
                     "robots": "User-Agent: * / Crawl-delay: 2 (2026-12-05 確認)",
                     "redistribution_of_raw": "not_committed (集英社サイトのデータ。号数・発売日の事実のみ派生利用)"})
    print(f"items={len(items)} parsed_ok={sum(1 for r in rows if r['parse_status'] == 'ok')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
