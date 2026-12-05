"""Data-quality checks on data/master. Exit 1 on any failure. Also used by pytest."""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import MASTER, load_yaml, read_csv  # noqa: E402

ALLOWED_VERIFICATION = {"secondary_archive_bibliographic", "primary_confirmed", "multi_source_confirmed", "unverified"}
ALLOWED_LEVELS = {"S", "A", "B", "C", "D", "U"}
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
        if not r["source_id"] or not r["madb_issue_ids"]:
            errs.append(f"{iid}: missing provenance")
        # future dates
        for f in ("publication_date", "release_date", "publication_date_combined_end"):
            if r[f] and r[f] > ref_date:
                errs.append(f"{iid}: {f} {r[f]} after reference date {ref_date}")
        # precision consistent with value
        p, d = r["date_precision"], r["publication_date"]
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
        if r["publication_date_combined_end"] and r["publication_date"] and r["publication_date_combined_end"] < r["publication_date"]:
            errs.append(f"{iid}: combined end date before start")
        # unverified data must not be marked as primary-confirmed
        if r["verification_status"] not in ALLOWED_VERIFICATION:
            errs.append(f"{iid}: bad verification_status {r['verification_status']}")
        src = sources.get(r["source_id"])
        if r["verification_status"] == "primary_confirmed" and (not src or src["layer"] != "1"):
            errs.append(f"{iid}: primary_confirmed but source layer is not 1")
        # release_date only from a source field (never derived)
        if r["release_date"] and r["source_id"].startswith("MADB") is False:
            errs.append(f"{iid}: release_date from unexpected source")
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
        if m["serialization_status"] == "ongoing" and m["end_date"]:
            errs.append(f"{m['manga_id']}: ongoing but end_date set")
    for p in read_csv(MASTER / "serialization_periods.csv"):
        if p["period_type"] not in ALLOWED_PERIOD_TYPES:
            errs.append(f"{p['period_id']}: bad period_type")
        if p["manga_id"] not in mids:
            errs.append(f"{p['period_id']}: unknown manga_id")
    for p in read_csv(MASTER / "publication_records.csv"):
        if p["manga_id"] not in mids or p["issue_id"] not in iids:
            errs.append(f"{p['publication_id']}: FK violation")
    return errs


def main() -> int:
    errs = check_all()
    for e in errs[:200]:
        print("FAIL", e)
    print(f"{len(errs)} validation errors")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
