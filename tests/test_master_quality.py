"""Integrity checks over committed master data (run in CI without raw data)."""
import json

from scripts.lib.common import MASTER, REPORTS, load_yaml, read_csv
from scripts.validate.validate_master import check_all


def test_validate_master_has_no_errors():
    errs = check_all()
    assert errs == [], errs[:20]


def test_issue_ids_sorted_and_well_formed():
    rows = read_csv(MASTER / "issue_master.csv")
    keys = [(int(r["issue_year"]), int(r["issue_number"])) for r in rows]
    assert keys == sorted(keys)
    for r in rows:
        assert r["issue_id"] == f"JUMP-{int(r['issue_year']):04d}-{int(r['issue_number']):02d}"


def test_magazine_lineage_boundary():
    """少年ジャンプ(SJ) → 週刊少年ジャンプ(WSJ) の切替は単調（SJの後にSJが再登場しない）。"""
    rows = read_csv(MASTER / "issue_master.csv")
    mags = [r["magazine_id"] for r in rows]
    first_wsj = mags.index("WSJ")
    assert set(mags[:first_wsj]) == {"SJ"}
    assert set(mags[first_wsj:]) == {"WSJ"}


def test_no_issue_after_reference_date():
    ref = load_yaml("project.yaml")["reference_date"]
    for r in read_csv(MASTER / "issue_master.csv"):
        for f in ("publication_date", "release_date"):
            assert not r[f] or r[f] <= ref, (r["issue_id"], f, r[f])


def test_coverage_does_not_claim_unknown_denominator():
    cov = json.loads((REPORTS / "coverage.json").read_text(encoding="utf-8"))
    assert cov["issue_capture_rate_to_reference_date"] is None or cov.get("denominator_source")
    for y in cov["per_year"]:
        if y["observed_physical_issues"] == 0:
            assert y["status"] == "no_data_in_source"


def test_unverified_not_promoted():
    """MADB由来（第2層）の行を一次資料確認済みにしない。"""
    srcs = {s["source_id"]: s for s in read_csv(MASTER / "source_master.csv")}
    for r in read_csv(MASTER / "issue_master.csv"):
        if srcs[r["source_id"]]["layer"] != "1":
            assert r["verification_status"] != "primary_confirmed"


def test_discrepancy_ids_unique():
    rows = read_csv(REPORTS / "discrepancies.csv")
    ids = [r["discrepancy_id"] for r in rows]
    assert len(ids) == len(set(ids))
