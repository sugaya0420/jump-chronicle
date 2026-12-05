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
    # 表示日付・発売日を分離（Gate 2）。最終回掲載号 2016年42号の発売日は集英社公式一覧で 2016-09-17（土）
    assert m["end_release_date"] == "2016-09-17"
    assert m["end_cover_date"] == "2016-10-03"
    assert m["end_date"] == m["end_release_date"]
    assert m["timeline_date_basis"].startswith("mixed") or m["timeline_date_basis"] == "release_date"


def test_gaki_daisho_1983_is_not_serialization_end(manga, pubs):
    m = manga["男一匹ガキ大将"]
    assert m["last_appearance_issue_id"] == "JUMP-1983-05"
    assert m["last_serialization_issue_id"] != "JUMP-1983-05"
    recs = [p for p in pubs if p["manga_id"] == m["manga_id"] and p["issue_id"] in ("JUMP-1983-04", "JUMP-1983-05")]
    assert recs and all(p["publication_type"] == "one_shot" for p in recs)   # 「特別巨弾読切」


@pytest.mark.parametrize("title", ["ONE PIECE", "HUNTER×HUNTER"])
def test_works_running_at_source_end_have_no_end(manga, title):
    """連載中の作品は終了号・終了日を持たない（基準日で埋めない）。"""
    m = manga[title]
    assert m["last_serialization_issue_id"] == ""
    assert m["end_date"] == ""
    assert m["serialization_status"] != "ended_candidate"


def test_hunter_gaps_are_unknown_not_hiatus(manga):
    m = manga["HUNTER×HUNTER"]
    periods = [p for p in read_csv(MASTER / "serialization_periods.csv") if p["manga_id"] == m["manga_id"]]
    assert any(p["period_type"] == "unknown" for p in periods)
    assert not any(p["period_type"] in ("confirmed_hiatus", "confirmed_non_publication") for p in periods)


def test_black_clover_end_from_list_not_reference_date(manga):
    """ブラッククローバーは Wikipedia 上 2023年38号で本誌終了（移籍）。MADB 目次は 2017年33号までなので終了号の照合は未了。"""
    m = manga["ブラッククローバー"]
    assert m["last_serialization_issue_id"] == "JUMP-2023-38"
    assert m["end_issue_appearance"] in ("no_contents_data", "present")
    assert m["verification_level"] == "U"


def test_ruri_dragon_listed_but_not_in_madb(manga):
    """ルリドラゴン（2022年連載開始）は MADB 目次の範囲外。Wikipedia 一覧にはあるが目次照合は未了。"""
    m = manga["ルリドラゴン"]
    assert not m["madb_candidate_id"]
    assert m["determination_status"] != "probable_serialization" or m["check_sources"] and "ZEBRACK" in m["check_sources"]


def test_listed_works_never_confirmed(manga):
    assert not any(m["determination_status"].startswith("confirmed") for m in manga.values())


def test_candidate_count_is_not_reported_as_serial_count():
    import json
    from scripts.lib.common import REPORTS
    c = json.loads((REPORTS / "candidate_classification.json").read_text(encoding="utf-8"))
    assert "正式連載作品数として扱わない" in c["note"]


def test_release_date_mismatches_resolved():
    import csv
    rows = {r["issue_id"]: r for r in csv.DictReader(open(MASTER / "issue_master.csv", encoding="utf-8"))}
    # 同種の発売日として比較し公式値を採用
    assert rows["JUMP-2014-34"]["release_date"] == "2014-07-19"
    assert rows["JUMP-2014-34"]["madb_date_released"] == "2014-07-21"
    # MADB dateReleased が表示日付と同値 → 別種の日付として別項目に保持
    for iid, off in (("JUMP-2016-41", "2016-09-12"), ("JUMP-2017-34", "2017-07-24")):
        assert rows[iid]["release_date"] == off
        assert rows[iid]["release_date_status"] == "different_date_kind"
        assert rows[iid]["madb_date_released"] == rows[iid]["cover_date"]


def test_candidate_files_keep_everything():
    import csv
    all_c = list(csv.DictReader(open(MASTER / "all_candidates.csv", encoding="utf-8")))
    prov = list(csv.DictReader(open(MASTER / "provisional_exclusions.csv", encoding="utf-8")))
    exc = list(csv.DictReader(open(MASTER / "excluded_candidates.csv", encoding="utf-8")))
    assert len(all_c) == 2297
    assert not exc, "確定除外は根拠がある場合のみ（現時点 0件）"
    assert all(r["determination_status"] == "unresolved" for r in prov)
    assert not any(r["determination_status"].startswith("confirmed") for r in all_c)


def _recon():
    import csv
    p = MASTER / "work_union.csv"
    if not p.exists():
        pytest.skip("work_union not generated")
    return list(csv.DictReader(open(p, encoding="utf-8")))


def test_wikipedia_reconciliation_key_works():
    u = _recon()
    def rows(t):
        return [r for r in u if r["title"] == t and r["in_wikipedia"] == "True"]
    k = rows("こちら葛飾区亀有公園前派出所")
    assert k and k[0]["in_madb"] == "True"
    assert k[0]["wiki_start_issue_id"] == "JUMP-1976-42" == k[0]["madb_first_serialization_issue_id"]
    assert k[0]["wiki_end_issue_id"] == "JUMP-2016-42" == k[0]["madb_last_serialization_issue_id"]
    d = rows("ドラゴンボール")
    assert d and d[0]["match_type"] == "creator_and_period"
    g = rows("男一匹ガキ大将")
    assert g and g[0]["wiki_end_issue_id"] == "JUMP-1973-13"  # 1983年5号は連載終了号ではない
    # ルリドラゴンは MADB 目次範囲外 → Wikipedia のみ
    assert all(r["in_madb"] == "False" for r in rows("ルリドラゴン"))
    # Wikipedia 一致では判定状態を上げない
    assert not any(r["determination_status"].startswith(("probable", "confirmed")) for r in u if r["determination_status"])
