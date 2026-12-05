"""Re-running the build on the same inputs must give byte-identical outputs.
Also checks that every release_date is copied verbatim from MADB dateReleased (no derivation).
Skipped when raw-derived interim files are absent (e.g. in CI)."""
import hashlib
import json
import subprocess
import sys

import pytest

from scripts.lib.common import INTERIM, MASTER, REPORTS, ROOT, read_csv

OUTPUTS = [MASTER / "issue_master.csv", MASTER / "issue_master.json", REPORTS / "coverage.json", REPORTS / "discrepancies.csv"]


def _sid():
    rows = read_csv(MASTER / "issue_master.csv")
    return rows[0]["source_id"]


def _h(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.mark.skipif(not any(INTERIM.glob("madb_jump_issues__*.jsonl")), reason="interim data not present")
def test_build_is_deterministic():
    sid = _sid()
    if not (INTERIM / f"madb_jump_issues__{sid}.jsonl").exists():
        pytest.skip("interim for committed source not present")
    before = {p: _h(p) for p in OUTPUTS}
    subprocess.run([sys.executable, "scripts/normalize/build_issue_master.py", "--source-id", sid], cwd=ROOT, check=True)
    after = {p: _h(p) for p in OUTPUTS}
    assert before == after


@pytest.mark.skipif(not any(INTERIM.glob("madb_jump_issues__*.jsonl")), reason="interim data not present")
def test_release_dates_are_verbatim():
    sid = _sid()
    p = INTERIM / f"madb_jump_issues__{sid}.jsonl"
    if not p.exists():
        pytest.skip()
    released = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        released[r["@id"].rsplit("/", 1)[-1]] = r.get("dateReleased")
    official = {}
    op = INTERIM / "shueisha_backnumber.csv"
    if op.exists():
        official = {r["official_id"]: r["release_date"] for r in read_csv(op)}
    for row in read_csv(MASTER / "issue_master.csv"):
        if not row["release_date"]:
            continue
        if row["release_date_source"] == "SHUEISHA_WSJ_BACKNUMBER":
            assert official.get(row["official_listing_id"]) == row["release_date"]
        else:
            assert row["release_date"] in {released[i] for i in row["madb_issue_ids"].split(";")}
