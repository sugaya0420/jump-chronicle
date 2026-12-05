"""Data-quality checks on data/master. Exit 1 on any failure. Also used by pytest."""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import MASTER, load_yaml, read_csv  # noqa: E402

ALLOWED_VERIFICATION = {"secondary_archive_bibliographic", "primary_official_listing", "primary_confirmed", "multi_source_confirmed", "unverified"}
ALLOWED_LEVELS = {"S", "A", "B", "C", "D", "U"}
ALLOWED_CONTENTS_STATUS = {"complete", "partial", "available_unverified", "missing", "conflicting"}
ALLOWED_PUB_TYPES = {"regular_candidate", "one_shot", "special", "serialization", "unclassified"}
ALLOWED_PERIOD_TYPES = {"regular_serialization", "irregular_serialization", "confirmed_hiatus", "confirmed_non_publication",
                        "suspension", "resumed_serialization", "transfer", "unknown"}


def check_all() -> list[str]:
    errs: list[str] = []
    ref_date = load_yaml("project.yaml")["reference_date"]
    issues = read_csv(MASTER / "issue_master.csv")
    sources = {s["source_id"]: s for s in read_csv(MASTER / "source_master.csv")}

    # primary key
    dup = [k for k, v in collections.Counter(r["issue_id"] for r in issues).items() if v > 1]
    if dup:
        errs.append(f"issue_master: duplicate issue_id {dup[:5]}")
    # natural key (year, number) unique
    nk = collections.Counter((r["issue_year"], r["issue_number"]) for r in issues)
    if any(v > 1 for v in nk.values()):
        errs.append("issue_master: duplicate (issue_year, issue_number)")
    # FK source
    bad = {r["source_id"] for r in issues if r["source_id"] not in sources}
    if bad:
        errs.append(f"issue_master: unknown source_id {bad}")
    present = {(r["issue_year"], r["issue_number"]) for r in issues}
    for r in issues:
        iid = r["issue_id"]
        # required provenance
        if not r["source_id"] or not (r["madb_issue_ids"] or r["official_listing_id"]):
            errs.append(f"{iid}: missing provenance")
        # future dates
        for f in ("cover_date", "release_date", "cover_date_combined_end"):
            if r[f] and r[f] > ref_date:
                errs.append(f"{iid}: {f} {r[f]} after reference date {ref_date}")
        # precision consistent with value
        p, d = r["date_precision"], r["cover_date"]
        if (p == "day" and len(d) != 10) or (p == "month" and len(d) != 7) or (p == "year" and len(d) != 4) or (p == "unknown" and d):
            errs.append(f"{iid}: date_precision {p} inconsistent with {d!r}")
        # combined issue integrity
        if r["combined_issue_number"]:
            if r["is_combined"] != "True":
                errs.append(f"{iid}: combined_issue_number without is_combined")
            a, b = r["combined_issue_number"].split("-")
            if a != r["issue_number"] or int(b) <= int(a):
                errs.append(f"{iid}: malformed combined_issue_number {r['combined_issue_number']}")
            if (r["issue_year"], b) in present:
                errs.append(f"{iid}: combined partner {b} also exists as separate issue")
        if r["cover_date_combined_end"] and r["cover_date"] and r["cover_date_combined_end"] < r["cover_date"]:
            errs.append(f"{iid}: combined end date before start")
        # unverified data must not be marked as primary-confirmed
        if r["verification_status"] not in ALLOWED_VERIFICATION:
            errs.append(f"{iid}: bad verification_status {r['verification_status']}")
        src = sources.get(r["source_id"])
        if r["verification_status"] == "primary_confirmed" and (not src or src["layer"] != "1"):
            errs.append(f"{iid}: primary_confirmed but source layer is not 1")
        # release_date only from a source field (never derived)
        if r["release_date"] and r["release_date_source"] not in sources:
            errs.append(f"{iid}: release_date without a recorded source field")
        if r["verification_status"] == "primary_official_listing" and (not r["official_listing_id"] or sources.get("SHUEISHA_WSJ_BACKNUMBER", {}).get("layer") != "1"):
            errs.append(f"{iid}: primary_official_listing without official listing id")
        if r["contents_status"] not in ALLOWED_CONTENTS_STATUS:
            errs.append(f"{iid}: bad contents_status {r['contents_status']}")
        if r["contents_status"] == "complete" and r["verification_status"] != "primary_confirmed":
            errs.append(f"{iid}: contents_status complete without primary confirmation")
        if (r["contents_status"] == "missing") != (r["contents_available"] != "True"):
            errs.append(f"{iid}: contents_status/contents_available mismatch")
        if r["contents_available"] == "True" and r["contents_item_count"] in ("", "0"):
            errs.append(f"{iid}: contents_available but no items")

    # CSV <-> JSON equality
    js = json.loads((MASTER / "issue_master.json").read_text(encoding="utf-8"))
    if len(js) != len(issues):
        errs.append("issue_master: csv/json row count differ")
    else:
        for c, j in zip(issues, js):
            for k, v in c.items():
                jv = j.get(k)
                jv = "" if jv is None else str(jv)
                if jv != v:
                    errs.append(f"{c['issue_id']}: csv/json mismatch on {k}: {v!r} vs {jv!r}")
                    break

    # manga / periods (populated in later phases)
    manga = read_csv(MASTER / "manga_master.csv")
    mids = {m["manga_id"] for m in manga}
    iids = {r["issue_id"] for r in issues}
    for m in manga:
        if m["verification_level"] not in ALLOWED_LEVELS:
            errs.append(f"{m['manga_id']}: bad verification_level")
        if m["start_date"] and m["end_date"] and m["end_date"] < m["start_date"]:
            errs.append(f"{m['manga_id']}: end before start")
        for f in ("first_issue_id", "last_issue_id"):
            if m[f] and m[f] not in iids:
                errs.append(f"{m['manga_id']}: {f} not in issue_master")
        pos = {r["issue_id"]: i for i, r in enumerate(issues)}
        chain = [m.get(f) for f in ("first_appearance_issue_id", "first_serialization_issue_id", "last_serialization_issue_id", "last_appearance_issue_id")]
        if chain[0] and chain[1] and pos[chain[0]] > pos[chain[1]]:
            errs.append(f"{m['manga_id']}: first_appearance after first_serialization")
        if chain[2] and chain[3] and pos[chain[2]] > pos[chain[3]]:
            errs.append(f"{m['manga_id']}: last_serialization after last_appearance")
        if chain[1] and chain[2] and pos[chain[1]] > pos[chain[2]]:
            errs.append(f"{m['manga_id']}: serialization end before start")
        if not m["last_serialization_issue_id"] and m["end_date"]:
            errs.append(f"{m['manga_id']}: end_date without last_serialization_issue_id")
        if m["verification_level"] in ("S", "A", "B") and m["source_id"].startswith("MADB"):
            errs.append(f"{m['manga_id']}: level {m['verification_level']} from MADB only")
        if m["serialization_status"] == "ongoing" and m["end_date"]:
            errs.append(f"{m['manga_id']}: ongoing but end_date set")
    for p in read_csv(MASTER / "serialization_periods.csv"):
        if p["period_type"] not in ALLOWED_PERIOD_TYPES:
            errs.append(f"{p['period_id']}: bad period_type")
        if p["manga_id"] not in mids:
            errs.append(f"{p['period_id']}: unknown manga_id")
        if p["period_type"] in ("confirmed_hiatus", "confirmed_non_publication") and p["verification_status"] == "candidate_unverified":
            errs.append(f"{p['period_id']}: hiatus/non-publication confirmed from unverified contents")
    ALLOWED_STATUS = {"confirmed_serialization", "probable_serialization", "possible_serialization",
                      "confirmed_one_shot", "confirmed_special", "unresolved"}
    if (MASTER / "all_candidates.csv").exists():
        for c in read_csv(MASTER / "all_candidates.csv"):
            if c["determination_status"] not in ALLOWED_STATUS:
                errs.append(f"{c['candidate_id']}: bad determination_status")
            if c["determination_status"].startswith("confirmed") and c["evidence_sources"].startswith("MADB") and ";" not in c["evidence_sources"]:
                errs.append(f"{c['candidate_id']}: confirmed from MADB pattern only")
            if c["determination_status"] == "probable_serialization" and ";" not in c["evidence_sources"]:
                errs.append(f"{c['candidate_id']}: probable without independent source")
    for r in issues:
        if r.get("timeline_date_basis") not in (None, "", "release_date", "cover_date_substitute", "unknown"):
            errs.append(f"{r['issue_id']}: bad timeline_date_basis")
        if r.get("timeline_date_basis") == "release_date" and r["timeline_date"] != r["release_date"]:
            errs.append(f"{r['issue_id']}: timeline_date != release_date")
    pub_ids = set()
    for p in read_csv(MASTER / "publication_records.csv"):
        if p["manga_id"] not in mids or p["issue_id"] not in iids:
            errs.append(f"{p['publication_id']}: FK violation")
        if p["publication_id"] in pub_ids:
            errs.append(f"{p['publication_id']}: duplicate publication_id")
        pub_ids.add(p["publication_id"])
        if p["publication_type"] not in ALLOWED_PUB_TYPES:
            errs.append(f"{p['publication_id']}: bad publication_type")
    return errs


def main() -> int:
    errs = check_all()
    for e in errs[:200]:
        print("FAIL", e)
    print(f"{len(errs)} validation errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
