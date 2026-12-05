"""Fixture tests for span segmentation and work-linking rules (Gate 2 re-review P1)."""
import csv

from scripts.lib.common import MASTER, read_csv
from scripts.lib.periods import segment_span


def kinds(labels, g=2):
    return [k for k, _, _ in segment_span(list(labels), g)]


def test_absence_continuing_to_latest_issue_is_unknown():
    seg = segment_span(list("PPPAAAA"), 2)
    assert seg[-1] == ("unknown_absent", 3, 6)


def test_short_trailing_absence_is_not_folded():
    # 末尾の短い非掲載も、両側を掲載に挟まれていないので連載区間に含めない
    assert kinds("PPPA") == ["serialization", "unknown_absent"]


def test_missing_contents_splits_absence():
    assert kinds("PPAANAAPP") == ["serialization", "unknown_absent", "unknown_no_contents", "unknown_absent", "serialization"]


def test_missing_contents_never_counts_as_absence():
    assert kinds("PNNNP") == ["serialization", "unknown_no_contents", "serialization"]


def test_short_gap_between_appearances_folded():
    assert kinds("PPAAPP") == ["serialization"]
    assert kinds("PPAAAPP") == ["serialization", "unknown_absent", "serialization"]


def test_segments_do_not_overlap():
    seg = segment_span(list("PAPPNNAAAPPA"), 2)
    covered = [i for _, a, b in seg for i in range(a, b + 1)]
    assert covered == list(range(12))


def _works():
    return {m["manga_id"]: m for m in read_csv(MASTER / "manga_master.csv")}


def test_irregular_ongoing_status_not_confirmed():
    m = next(x for x in _works().values() if x["canonical_title"] == "HUNTER×HUNTER")
    assert m["serialization_status"] == "ongoing_candidate"
    fv = [f for f in read_csv(MASTER / "field_verifications.csv") if f["manga_id"] == m["manga_id"] and f["field"] == "serialization_status"]
    assert fv and fv[0]["result"] != "present"
    assert "ongoing_not_confirmed_irregular" in (m["review_flags"] or "")


def test_same_title_different_work_not_merged():
    links = [l for l in read_csv(MASTER / "work_candidate_links.csv") if l["candidate_titles"] == "マリオ"]
    wiki_1980 = [l for l in links if l["search_basis"] == "exact_title"]
    assert wiki_1980 and all(l["decision"] == "rejected" for l in wiki_1980)


def test_special_does_not_extend_serialization():
    m = next(x for x in _works().values() if x["canonical_title"] == "男一匹ガキ大将")
    assert m["last_serialization_issue_id"] == "JUMP-1973-13"
    assert m["last_appearance_issue_id"] == "JUMP-1983-05"
    for p in read_csv(MASTER / "serialization_periods.csv"):
        if p["manga_id"] == m["manga_id"]:
            assert p["end_issue_id"] <= "JUMP-1973-13"


def test_no_candidate_linked_to_two_works():
    owners = {}
    for l in read_csv(MASTER / "work_candidate_links.csv"):
        if l["decision"] == "linked":
            assert l["candidate_id"] not in owners or owners[l["candidate_id"]] == l["wiki_no"], l
            owners[l["candidate_id"]] = l["wiki_no"]


def test_publication_counts_match_files():
    import json
    from scripts.lib.common import REPORTS
    s = json.loads((REPORTS / "wiki_master_summary.json").read_text(encoding="utf-8"))
    n = sum(1 for _ in csv.DictReader(open(MASTER / "publication_records.csv", encoding="utf-8")))
    assert s["publication_records"]["stored_in_repository"] == n


def test_madb_only_candidates_not_auto_promoted():
    for m in _works().values():
        if m["candidate_class"] == "madb_only_serialization_candidate":
            assert m["determination_status"] == "unresolved"


def test_strict_mode_fails_on_missing_input(tmp_path):
    import os
    import subprocess
    import sys
    from scripts.lib.common import ROOT
    env = dict(os.environ, JC_STRICT="1")
    r = subprocess.run([sys.executable, "scripts/normalize/parse_wikipedia_list.py", "--wikitext", str(tmp_path / "none.wikitext")],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 2 and "strict" in r.stdout
    env.pop("JC_STRICT")
    r = subprocess.run([sys.executable, "scripts/normalize/parse_wikipedia_list.py", "--wikitext", str(tmp_path / "none.wikitext")],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0
