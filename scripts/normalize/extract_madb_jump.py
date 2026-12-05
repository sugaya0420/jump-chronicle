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
import collections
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
    "madb_content_id", "madb_publication_id",
]


PREFIXES = ("schema:", "ma:", "rdfs:", "madbdata:", "dcterms:")


def normalize_record(r: dict) -> dict:
    """Make 1.2.x records (prefixed keys, {'@id'} wrappers) look like ver1.1 records."""
    out = {}
    for k, v in r.items():
        nk = k
        for p in PREFIXES:
            if k.startswith(p):
                nk = k[len(p):]
                break
        if isinstance(v, dict) and set(v) == {"@id"} and nk not in ("@id",):
            v = v["@id"]
        elif isinstance(v, list):
            v = [x["@id"] if isinstance(x, dict) and set(x) == {"@id"} else x for x in v]
        out[nk] = v
    return out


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
    skip = next((x.get("skip_files", []) for x in load_yaml("sources.yaml")["sources"] if x["source_id"] == sid), [])
    zips = sorted(z for z in (RAW / "madb" / sid).glob("*json*.zip") if not any(pat in z.name for pat in skip))
    if not zips:
        print(f"no zips in {RAW / 'madb' / sid}", file=sys.stderr)
        return 1

    magazines, issues, extra = {}, {}, []
    # pass 1: magazines + issues (with blank nodes resolved per file)
    for zp in zips:
        for member, doc in iter_json_members(zp):
            graph = [normalize_record(r) for r in doc.get("@graph", [])]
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
    # pass 2: records pointing at selected issues (1.2.x: contents are class:Supplement with
    # relatedCollectionOfMagazine; issue -> ordered hasPart lists live in a separate file)
    order_lists = {}
    publications = {}
    for zp in zips:
        for member, doc in iter_json_members(zp):
            for raw in doc.get("@graph", []):
                r = normalize_record(raw)
                t = type_of(r)
                lid = madb_local_id(r.get("@id"))
                if t.endswith("MangaMagazineIssue") or t.endswith("MangaMagazine"):
                    continue
                if not t and lid in issues and r.get("hasPart"):
                    order_lists[lid] = [madb_local_id(h) for h in as_list(r["hasPart"])]
                    continue
                if t.endswith("MangaMagazinePublication"):
                    publications[lid] = r
                    continue
                targets = as_list(r.get("isPartOf")) + as_list(r.get("relatedCollectionOfMagazine"))
                if any(madb_local_id(p) in issues for p in targets):
                    rr = dict(r)
                    rr["_file"] = f"{zp.name}:{member}"
                    extra.append(rr)
    # attach separate-file contents to issues in hasPart order (fallback: page order)
    by_issue = collections.defaultdict(list)
    for r in extra:
        for p in as_list(r.get("relatedCollectionOfMagazine")) + as_list(r.get("isPartOf")):
            if madb_local_id(p) in issues:
                by_issue[madb_local_id(p)].append(r)
    for lid, recs in by_issue.items():
        if issues[lid].get("_hasPart_resolved") and any(issues[lid]["_hasPart_resolved"]):
            continue
        pos = {sid_: i for i, sid_ in enumerate(order_lists.get(lid, []))}
        recs.sort(key=lambda r: (pos.get(madb_local_id(r["@id"]), 10**9), page_num(r.get("pageStart")) or 0, madb_local_id(r["@id"])))
        issues[lid]["_hasPart_resolved"] = recs
    used_pubs = {madb_local_id(r.get("relatedCollectionOfManga")) for r in extra if r.get("relatedCollectionOfManga")}
    pub_rows = []
    for pid in sorted(used_pubs):
        pr = publications.get(pid)
        if not pr:
            pub_rows.append({"madb_publication_id": pid, "title": None, "title_reading": None, "creator": None, "date_published": None, "note": "NOT_IN_DATASET"})
            continue
        tt, rd = plain_value(pr.get("name"))
        cr, _ = plain_value(pr.get("creator"))
        nt, _ = plain_value(pr.get("note"))
        pub_rows.append({"madb_publication_id": pid, "title": tt, "title_reading": rd, "creator": cr,
                         "date_published": pr.get("datePublished"), "note": nt})
    if pub_rows:
        write_csv(REFERENCE / f"madb_publications__{sid}.csv", pub_rows,
                  ["madb_publication_id", "title", "title_reading", "creator", "date_published", "note"])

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
                "seq_in_issue": i, "madb_blank_node": n.get("@id") if str(n.get("@id", "")).startswith("_:") else None, "genre": n.get("genre"),
                "title": title, "title_reading": reading, "headline": hl, "creator": cr, "creator_reading": crr,
                "original_creator": oc, "contributor": co, "page_start": page_num(n.get("pageStart")),
                "page_end": page_num(n.get("pageEnd")), "page_exclude": page_num(n.get("pageExclude")),
                "note": note, "item_condition": cond, "source_id": sid,
                "madb_content_id": None if str(n.get("@id", "")).startswith("_:") else madb_local_id(n.get("@id")),
                "madb_publication_id": madb_local_id(n.get("relatedCollectionOfManga")) if n.get("relatedCollectionOfManga") else None,
            })
    write_csv(INTERIM / f"madb_jump_contents__{sid}.csv", rows, CONTENT_FIELDS)
    print(f"{sid}: magazines={len(magazines)} issues={len(issues)} contents={len(rows)} child_records={len(extra)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
