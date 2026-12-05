"""Parse ja.wikipedia「週刊少年ジャンプ連載作品の一覧」wikitext (a fixed revision) into a flat CSV.

Source layer: 4 (general encyclopedia; cites 本誌各号 and 西村繁男『まんが編集術』巻末リスト(〜1998)).
Independence from MADB: not stated as derived from MADB (references only), so treated as an independent list,
but it is NOT a specialist source and NOT primary. Its values are never used to confirm anything by themselves.
Raw wikitext is CC BY-SA 4.0; it is kept in data/raw (not committed). Output: data/interim/wikipedia_wsj_list.csv
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, ROOT, sha256_file, write_csv, write_json  # noqa: E402

FIELDS = ["wiki_no", "section", "title", "title_reading", "ongoing", "creator", "original_creator", "start_raw", "end_raw",
          "start_issue_id", "end_issue_id", "end_status", "notes", "source_id", "revid"]


def strip_templates(s: str) -> str:
    s = re.sub(r"<ref[^>]*/>", "", s)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{Display none\|[^{}]*\}\}", "", s)
    s = re.sub(r"\{\{Small\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"<br\s*/?>", " / ", s)
    s = re.sub(r"<[^>]+>", "", s)
    return s.strip(" 　")


def split_cells(line: str) -> list[str]:
    cells, depth, cur, i = [], 0, "", 0
    body = line[1:]  # drop leading '|'
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"):
            depth -= 1; cur += two; i += 2; continue
        if two == "||" and depth == 0:
            cells.append(cur); cur = ""; i += 2; continue
        cur += body[i]; i += 1
    cells.append(cur)
    out = []
    for c in cells:  # drop "attr|" prefix at top level
        depth, cut = 0, None
        for j in range(len(c)):
            t = c[j:j + 2]
            if t in ("{{", "[["):
                depth += 1
            elif t in ("}}", "]]"):
                depth -= 1
            elif c[j] == "|" and depth == 0 and c[j - 1:j + 1] != "||":
                cut = j
                break
        out.append(c[cut + 1:] if cut is not None and ("style=" in c[:cut] or "align" in c[:cut] or not c[:cut].strip()) else c)
    return out


def issue_id(raw: str):
    m = re.match(r"(\d{4})\.(\d{1,2})", raw or "")
    return f"JUMP-{int(m.group(1)):04d}-{int(m.group(2)):02d}" if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wikitext", default=str(ROOT / "data/raw/wikipedia/週刊少年ジャンプ連載作品の一覧.wikitext"))
    ap.add_argument("--meta", default=str(ROOT / "data/raw/wikipedia/週刊少年ジャンプ連載作品の一覧.meta.json"))
    a = ap.parse_args()
    if not Path(a.wikitext).exists():
        import os
        if os.environ.get('JC_STRICT') == '1' and not os.environ.get('JC_PUBLIC_ONLY'):
            print('ERROR: wikipedia raw wikitext not present (strict mode)')
            return 2
        print("wikipedia raw wikitext not present; skip (see data/reference/fetch_manifest_wikipedia.json)")
        return 0
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8"))
    text = re.sub(r"<!--.*?-->", "", Path(a.wikitext).read_text(encoding="utf-8"), flags=re.S)  # 編集用テンプレート例を除外
    lines = text.splitlines()
    rows, section, no = [], None, None
    for ln in lines:
        if ln.startswith("== 紙版作品"):
            section = "print"
        elif ln.startswith("== 電子版限定作品"):
            section = "digital_only"
        elif ln.startswith("== 凡例"):
            section = None
        if section is None:
            continue
        m = re.match(r"^!\s*(\d{3,4})\s*$", ln)
        if m:
            no = m.group(1); continue
        if no and ln.startswith("|") and not ln.startswith(("|-", "|}", "|+")):
            cells = split_cells(ln)
            if len(cells) < 6:
                no = None; continue
            reading = re.search(r"\{\{Display none\|([^{}]*)\}\}", cells[0])
            title_raw = cells[0]
            ongoing = "'''" in title_raw
            start_raw, end_raw = strip_templates(cells[3]), strip_templates(cells[4])
            end_status = "ongoing" if "連載中" in end_raw else ("not_stated" if end_raw in ("－", "-", "") else "ended")
            rows.append({"wiki_no": f"{section[0]}{no}", "section": section, "title": strip_templates(title_raw),
                         "title_reading": reading.group(1) if reading else None, "ongoing": ongoing,
                         "creator": strip_templates(cells[1]).rstrip("※⇒ "), "original_creator": None if strip_templates(cells[2]) in ("－", "") else strip_templates(cells[2]),
                         "start_raw": start_raw, "end_raw": end_raw, "start_issue_id": issue_id(start_raw),
                         "end_issue_id": issue_id(end_raw) if end_status == "ended" else None, "end_status": end_status,
                         "notes": strip_templates(" ".join(cells[5:])) or None, "source_id": "WIKIPEDIA_WSJ_LIST", "revid": meta["revid"]})
            no = None
    write_csv(INTERIM / "wikipedia_wsj_list.csv", rows, FIELDS)
    write_json(ROOT / "data/reference/fetch_manifest_wikipedia.json", {
        "source_id": "WIKIPEDIA_WSJ_LIST", "title": meta["title"], "revid": meta["revid"], "timestamp": meta["timestamp"],
        "permalink": meta["permalink"], "sha1_wikitext": meta["sha1"], "sha256_wikitext": sha256_file(Path(a.wikitext)),
        "license": meta["license"], "fetched_at": meta["fetched_at"], "rows": len(rows),
        "rows_print": sum(1 for r in rows if r["section"] == "print"), "rows_digital_only": sum(1 for r in rows if r["section"] == "digital_only"),
        "redistribution_of_raw": "not_committed（CC BY-SA。派生CSVも data/interim で非コミット）"})
    print(f"wikipedia rows={len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
