"""Regression tests for the spec §7.3 key works on MADB-derived CANDIDATE data.

These assert what the MADB 目次 shows and how the pipeline classifies it. They do NOT mean the facts are
primary-source confirmed: verification_level must stay 'U' until verification_records say otherwise.
External cross-check for こち亀 (ChatGPT Gate 1): bunshun.jp/articles/-/4172, jajanken.net (layer 3/4, not yet
recorded in verification_records).
"""
import pytest

from scripts.lib.common import MASTER, read_csv


@pytest.fixture(scope="module")
def manga():
    return {m["canonical_title"]: m for m in read_csv(MASTER / "manga_master.csv")}


@pytest.fixture(scope="module")
def pubs():
    return read_csv(MASTER / "publication_records.csv")


def test_kochikame_one_shot_then_serialization(manga):
    m = manga["こちら葛飾区亀有公園前派出所"]
    assert m["first_appearance_issue_id"] == "JUMP-1976-29"      # 初掲載（読切）
    assert m["first_serialization_issue_id"] == "JUMP-1976-42"   # 正式連載開始
    assert m["first_issue_id"] == m["first_serialization_issue_id"]
    assert m["first_appearance_issue_id"] != m["first_serialization_issue_id"]
    assert m["verification_level"] == "U"                        # 一次資料確認は別管理


def test_kochikame_end(manga):
    m = manga["こちら葛飾区亀有公園前派出所"]
    assert m["last_serialization_issue_id"] == "JUMP-2016-42"
    assert m["end_date"] == "2016-10-03"


def test_gaki_daisho_1983_is_not_serialization_end(manga, pubs):
    m = manga["男一匹ガキ大将"]
    assert m["last_appearance_issue_id"] == "JUMP-1983-05"
    assert m["last_serialization_issue_id"] != "JUMP-1983-05"
    recs = [p for p in pubs if p["manga_id"] == m["manga_id"] and p["issue_id"] in ("JUMP-1983-04", "JUMP-1983-05")]
    assert recs and all(p["publication_type"] == "one_shot" for p in recs)   # 「特別巨弾読切」


@pytest.mark.parametrize("title", ["ONE PIECE", "HUNTER×HUNTER", "ブラッククローバー"])
def test_works_running_at_source_end_have_no_end(manga, title):
    """MADB目次の収録末尾まで続く作品は終了号・終了日を持たない（基準日で埋めない）。"""
    m = manga[title]
    assert m["last_serialization_issue_id"] == ""
    assert m["end_date"] == ""
    assert m["serialization_status"] != "ended_candidate"


def test_hunter_gaps_are_unknown_not_hiatus(manga):
    m = manga["HUNTER×HUNTER"]
    periods = [p for p in read_csv(MASTER / "serialization_periods.csv") if p["manga_id"] == m["manga_id"]]
    assert any(p["period_type"] == "unknown" for p in periods)
    assert not any(p["period_type"] in ("confirmed_hiatus", "confirmed_non_publication") for p in periods)


def test_ruri_dragon_absent_from_madb(manga):
    """ルリドラゴン（2022年連載開始）は MADB 1.2.22 の目次に無い。欠損として扱い、存在しない作品とはみなさない。"""
    assert "ルリドラゴン" not in manga


def test_candidate_count_is_not_reported_as_serial_count():
    import json
    from scripts.lib.common import REPORTS
    c = json.loads((REPORTS / "candidate_classification.json").read_text(encoding="utf-8"))
    assert "正式連載作品数として扱わない" in c["note"]
