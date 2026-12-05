"""Extract Shonen Jump / Weekly Shonen Jump records from MADB JSON-LD zips.

Generic over dataset versions: scans every *_json.zip in data/raw/madb/<source_id>/ and selects
  * magazine records (class:MangaMagazine) whose identifier is in config magazine_lineage,
  * issue records (class:MangaMagazineIssue) whose isPartOf is one of those magazines,
  * any other record whose isPartOf points at a selected issue (newer releases may split
    contents/細目 into separate files),
  * blank nodes referenced via hasPart / provider (resolved inside the same JSON file; blank-node
    labels are file-scoped).

Outputs (deterministic order):
  data/interim/madb_jump_issues__<sid>.jsonl      full issue records with resolved blank nodes (gitignored)
  data/interim/madb_jump_contents__<sid>.csv      one row per contents item (目次細目)
  data/reference/madb_jump_magazines__<sid>.json  magazine-level records
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, RAW, REFERENCE, load_yaml, madb_local_id, plain_value, write_csv, write_json  # noqa: E402

CONTENT_FIELDS = [
    "content_row_id", "madb_issue_id", "issue_label", "seq_in_issue", "madb_blank_node", "genre",
    "title", "title_reading", "headline", "creator", "creator_reading", "original_creator",
    "contributor", "page_start", "page_end", "page_exclude", "note", "item_condition", "source_id",
]


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def type_of(rec) -> str:
    t = rec.get("@type")
    return t if isinstance(t, str) else ",".join(map(str, as_list(t)))


def iter_json_members(zpath: Path):
    with zipfile.ZipFile(zpath) as z:
        for name in sorted(z.namelist()):
            if name.endswith(".json"):
                with z.open(name) as f:
                    yield name, json.load(io.TextIOWrapper(f, encoding="utf-8"))


def page_num(v):
    if v in (None, ""):
        return None
    try:
        x = float(str(v).rstrip("p"))
        return int(x) if x.is_integer() else x
    except ValueError:
        return str(v)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    a = ap.parse_args()
    sid = a.source_id
    lineage = {m["madb_id"] for m in load_yaml("project.yaml")["magazine_lineage"]}
    zips = sorted((RAW / "madb" / sid).glob("*json*.zip"))
    if not zips:
        print(f"no zips in {RAW / 'madb' / sid}", file=sys.stderr)
        return 1

    magazines, issues, extra = {}, {}, []
    # pass 1: magazines + issues (with blank nodes resolved per file)
    for zp in zips:
        for member, doc in iter_json_members(zp):
            graph = doc.get("@graph", [])
            bnodes = {r["@id"]: r for r in graph if str(r.get("@id", "")).startswith("_:")}
            for r in graph:
                t = type_of(r)
                lid = madb_local_id(r.get("@id"))
                if t.endswith("MangaMagazine") and lid in lineage:
                    magazines[lid] = r
                elif t.endswith("MangaMagazineIssue") and any(madb_local_id(p) in lineage for p in as_list(r.get("isPartOf"))):
                    rr = dict(r)
                    rr["_hasPart_resolved"] = [bnodes.get(h if isinstance(h, str) else h.get("@id")) for h in as_list(r.get("hasPart"))]
                    rr["_provider_resolved"] = [bnodes.get(h if isinstance(h, str) else h.get("@id")) for h in as_list(r.get("provider"))]
                    rr["_file"] = f"{zp.name}:{member}"
                    if lid in issues:
                        print(f"warning: duplicate @id {lid}", file=sys.stderr)
                    issues[lid] = rr
    # pass 2: separate records pointing at selected issues (newer releases)
    for zp in zips:
        for member, doc in iter_json_members(zp):
            for r in doc.get("@graph", []):
                t = type_of(r)
                if t.endswith("MangaMagazineIssue") or t.endswith("MangaMagazine"):
                    continue
                if any(madb_local_id(p) in issues for p in as_list(r.get("isPartOf"))):
                    rr = dict(r)
                    rr["_file"] = f"{zp.name}:{member}"
                    extra.append(rr)

    INTERIM.mkdir(parents=True, exist_ok=True)
    with open(INTERIM / f"madb_jump_issues__{sid}.jsonl", "w", encoding="utf-8") as f:
        for lid in sorted(issues):
            f.write(json.dumps(issues[lid], ensure_ascii=False, sort_keys=True) + "\n")
    if extra:
        with open(INTERIM / f"madb_jump_issue_children__{sid}.jsonl", "w", encoding="utf-8") as f:
            for r in sorted(extra, key=lambda x: str(x.get("@id"))):
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    write_json(REFERENCE / f"madb_jump_magazines__{sid}.json", [magazines[k] for k in sorted(magazines)])

    rows = []
    for lid in sorted(issues):
        iss = issues[lid]
        for i, n in enumerate(iss["_hasPart_resolved"], 1):
            if n is None:
                rows.append({"content_row_id": f"{lid}#{i:03d}", "madb_issue_id": lid, "issue_label": iss.get("label"),
                             "seq_in_issue": i, "note": "UNRESOLVED_BLANK_NODE", "source_id": sid})
                continue
            title, reading = plain_value(n.get("name"))
            cr, crr = plain_value(n.get("creator"))
            oc, _ = plain_value(n.get("originalWorkCreator"))
            co, _ = plain_value(n.get("contributor"))
            hl, _ = plain_value(n.get("alternativeHeadline"))
            note, _ = plain_value(n.get("note"))
            cond, _ = plain_value(n.get("itemCondition"))
            rows.append({
                "content_row_id": f"{lid}#{i:03d}", "madb_issue_id": lid, "issue_label": iss.get("label"),
                "seq_in_issue": i, "madb_blank_node": n.get("@id"), "genre": n.get("genre"),
                "title": title, "title_reading": reading, "headline": hl, "creator": cr, "creator_reading": crr,
                "original_creator": oc, "contributor": co, "page_start": page_num(n.get("pageStart")),
                "page_end": page_num(n.get("pageEnd")), "page_exclude": page_num(n.get("pageExclude")),
                "note": note, "item_condition": cond, "source_id": sid,
            })
    write_csv(INTERIM / f"madb_jump_contents__{sid}.csv", rows, CONTENT_FIELDS)
    print(f"{sid}: magazines={len(magazines)} issues={len(issues)} contents={len(rows)} child_records={len(extra)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
