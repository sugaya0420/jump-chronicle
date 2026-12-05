"""Decode Zebrack magazine_issue_index protobuf responses (raw kept on the owner's Mac / data/raw; never committed).

Schema is not published; fields inferred by generic decoding (see docs/research_policy.md):
  top-level 53 -> repeated 1 { 3: title (with notes like (巻頭カラー)), 4: credit, 6: start page, 7: zebrack title_id }
Output: data/interim/zebrack_contents.csv (not committed). Zebrack = publisher's digital edition (layer 1 for the
digital edition; may differ from print). Used only for verification per owner decision 2026-12-05.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, ROOT, write_csv  # noqa: E402


def varint(b: bytes, i: int):
    v = s = 0
    while True:
        x = b[i]; i += 1
        v |= (x & 0x7F) << s; s += 7
        if not x & 0x80:
            return v, i


def fields(b: bytes):
    i, out = 0, []
    while i < len(b):
        k, i = varint(b, i)
        f, t = k >> 3, k & 7
        if t == 0:
            v, i = varint(b, i)
        elif t == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        elif t == 1:
            v = b[i:i + 8]; i += 8
        elif t == 5:
            v = b[i:i + 4]; i += 4
        else:
            raise ValueError(f"wire type {t}")
        out.append((f, t, v))
    return out


def parse(buf: bytes):
    rows = []
    for f, t, v in fields(buf):
        if f != 53 or t != 2:
            continue
        for f2, t2, v2 in fields(v):
            if f2 != 1 or t2 != 2:
                continue
            d = {}
            for f3, t3, v3 in fields(v2):
                if f3 in (3, 4) and t3 == 2:
                    d[f3] = v3.decode("utf-8", "replace")
                elif f3 in (6, 7) and t3 == 0:
                    d[f3] = v3
            if 3 in d:
                rows.append(d)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index-dir", default=str(ROOT / "data/raw/zebrack/index"))
    a = ap.parse_args()
    d = Path(a.index_dir)
    if not d.exists():
        import os
        if os.environ.get('JC_STRICT') == '1' and not os.environ.get('JC_PUBLIC_ONLY'):
            print('ERROR: zebrack raw index not present (strict mode)')
            return 2
        print("zebrack raw index not present; skip")
        return 0
    # backnumber id (集英社公式一覧の id。合併号は後ろの号数のこともある) -> issue_id（合併号は前の号数）
    official = {}
    op = INTERIM / "shueisha_backnumber.csv"
    if op.exists():
        with open(op, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["parse_status"] == "ok":
                    official[r["official_id"]] = f"JUMP-{int(r['issue_year']):04d}-{int(r['issue_number']):02d}"
    out = []
    for p in sorted(d.glob("*.bin")):
        m = re.match(r"(\d{4})-(\d{1,2})_(\d+)\.bin", p.name)
        if not m:
            continue
        iid = official.get(f"{m.group(1)}-{m.group(2)}") or official.get(f"{m.group(1)}-{int(m.group(2))}") \
            or f"JUMP-{int(m.group(1)):04d}-{int(m.group(2)):02d}"
        try:
            rows = parse(p.read_bytes())
        except Exception as e:  # noqa: BLE001
            out.append({"issue_id": iid, "zebrack_issue_id": m.group(3), "seq": None, "raw_title": None, "title": None,
                        "credit": None, "start_page": None, "zebrack_title_id": None, "parse_status": f"error:{e}"})
            continue
        for n, r in enumerate(rows, 1):
            raw = r[3]
            title = re.sub(r"[（(][^）)]*(カラー|読切|読み切り|特別|出張|休載|最終回|新連載|連載)[^）)]*[）)]", "", raw)
            title = re.sub(r"\s*(モノクロ版|カラー版)$", "", title).strip()
            out.append({"issue_id": iid, "zebrack_issue_id": m.group(3), "seq": n, "raw_title": raw, "title": title,
                        "credit": r.get(4), "start_page": r.get(6), "zebrack_title_id": r.get(7), "parse_status": "ok"})
    write_csv(INTERIM / "zebrack_contents.csv", out, ["issue_id", "zebrack_issue_id", "seq", "raw_title", "title", "credit",
                                                       "start_page", "zebrack_title_id", "parse_status"])
    print(f"zebrack rows={len(out)} issues={len({r['issue_id'] for r in out})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
