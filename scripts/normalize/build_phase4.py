"""Phase 4: classify MADB contents items and work candidates; build publication_records, manga_master,
serialization_periods, excluded_candidates.

Everything produced here is CANDIDATE data from a single layer-2 source (MADB), verification_level U.
Do not report the number of manga_master rows as the number of serialised works.

Record-level publication_type (from MADB 目次 headline/note only):
  one_shot   : 読切 / 読み切り
  special    : 番外編 / 特別編 / 出張掲載 / 外伝 / 4コマ企画 (multi-author)
  regular_candidate : everything else (an episode of something; not yet known whether serial)

Work-level candidate_class:
  serialization_candidate : at least one consecutive run of >= RUN_MIN regular_candidate appearances
                            (run = appearances in issue order where at most MAX_GAP issues that HAVE contents data
                            lack the work; issues without contents data neither break nor extend evidence),
                            or an explicit 新連載 marker followed by >= 2 further appearances.
  one_shot_candidate      : every appearance is one_shot, or all appearances fit in <= 2 consecutive issues
  special_or_project      : every appearance is special
  unclassified            : anything else (kept for review)
Repeated appearances alone are NOT serialisation evidence (ChatGPT Gate 1).

determination_status (ChatGPT Gate 2; evidence order = primary source > independent specialist source > appearance pattern):
  confirmed_serialization / confirmed_one_shot / confirmed_special : need primary-source evidence (none yet)
  probable_serialization : pattern + agreement with an independent specialist list (not yet available)
  possible_serialization : appearance pattern only (MADB contents)
  unresolved             : everything else. Appearance count alone never confirms an exclusion.
Files: all_candidates / serialization_candidates / classification_review_queue / provisional_exclusions /
excluded_candidates (evidence-based confirmed exclusions only; currently none).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, load_yaml, read_csv, write_csv, write_json  # noqa: E402

RUN_MIN = 4
MAX_GAP = 2
ONE_SHOT_RE = re.compile(r"読切|読み切り|よみきり")
SPECIAL_RE = re.compile(r"番外編|特別編|出張掲載|外伝|4コマ|４コマ|より出張")
NEW_SERIAL_RE = re.compile(r"新連載")
FINAL_RE = re.compile(r"最終回|最終話|完結")

MANGA_FIELDS = ["manga_id", "canonical_title", "title_reading", "first_issue_id", "last_issue_id", "start_date", "end_date",
                "date_precision", "serialization_status", "serialization_type", "elapsed_duration_days", "elapsed_duration_years",
                "published_issue_count", "primary_genre_id", "key_color", "verification_level", "notes", "last_verified_at",
                "first_appearance_issue_id", "first_serialization_issue_id", "last_serialization_issue_id", "last_appearance_issue_id",
                "first_serialization_basis", "last_serialization_basis", "candidate_class", "creators", "source_id",
                "determination_status", "start_cover_date", "end_cover_date", "start_release_date", "end_release_date",
                "timeline_date_basis"]
PUB_FIELDS = ["publication_id", "manga_id", "issue_id", "raw_title", "chapter_number", "chapter_title", "publication_type",
              "page_start", "source_id", "verification_status", "madb_content_row_id"]
PERIOD_FIELDS = ["period_id", "manga_id", "period_type", "start_issue_id", "end_issue_id", "start_date", "end_date",
                 "source_id", "verification_status", "basis", "date_basis"]
EXC_FIELDS = ["candidate_id", "raw_title", "reason", "first_issue_id", "source_id", "review_status",
              "candidate_class", "last_issue_id", "issues_with_item", "evidence"]
CAND_FIELDS = ["candidate_id", "candidate_key", "raw_titles", "creators", "first_appearance_issue_id", "last_appearance_issue_id",
               "issues_with_item", "items", "longest_run", "run_count", "record_types", "has_new_serial_marker",
               "has_final_marker", "candidate_class", "determination_status", "rule_applied", "reason", "evidence",
               "evidence_sources", "confirmation_state", "review_queue_reason", "source_id"]
BOUNDARY_RUN_MAX = 6


def norm(t: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", t or ""))


def mid(key: str) -> str:
    return "M" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]


def chapter_no(h: str):
    h = unicodedata.normalize("NFKC", h or "")
    m = re.search(r"(?:第|No\.|#|Stage|ページ|LUCKY:?)\s*(\d+)", h)
    if not m:
        m = re.match(r"\s*(\d+)[.\s]", h)
    return int(m.group(1)) if m else None


def rec_type(c) -> str:
    text = f"{c['headline'] or ''} {c['note'] or ''}"
    if ONE_SHOT_RE.search(text):
        return "one_shot"
    if SPECIAL_RE.search(text):
        return "special"
    return "regular_candidate"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    sid = ap.parse_args().source_id
    ref_date = load_yaml("project.yaml")["reference_date"]
    issues = read_csv(MASTER / "issue_master.csv")
    order = {r["issue_id"]: i for i, r in enumerate(issues)}
    by_id = {r["issue_id"]: r for r in issues}
    by_madb = {m: r for r in issues for m in r["madb_issue_ids"].split(";")}
    has_contents = [r["contents_available"] == "True" for r in issues]
    last_contents_idx = max(i for i, v in enumerate(has_contents) if v)

    items = [c for c in read_csv(INTERIM / f"madb_jump_contents__{sid}.csv") if c["genre"] == "マンガ作品" and c["madb_issue_id"] in by_madb]
    groups = collections.defaultdict(list)
    for c in items:
        groups[norm(c["title"])].append(c)

    manga, pubs, periods, excluded, cand_rows = [], [], [], [], []
    for key in sorted(groups):
        cs = sorted(groups[key], key=lambda c: (order[by_madb[c["madb_issue_id"]]["issue_id"]], int(c["seq_in_issue"])))
        typed = [(c, rec_type(c), by_madb[c["madb_issue_id"]]["issue_id"]) for c in cs]
        idx_all = sorted({order[i] for _, _, i in typed})
        idx_reg = sorted({order[i] for _, t, i in typed if t == "regular_candidate"})
        # consecutive runs over regular_candidate appearances
        runs, cur = [], []
        for ix in idx_reg:
            if cur:
                missing_with_contents = sum(1 for k in range(cur[-1] + 1, ix) if has_contents[k])
                if missing_with_contents > MAX_GAP:
                    runs.append(cur)
                    cur = []
            cur.append(ix)
        if cur:
            runs.append(cur)
        long_runs = [r for r in runs if len(r) >= RUN_MIN]
        new_marker = [order[i] for c, t, i in typed if NEW_SERIAL_RE.search(f"{c['headline']} {c['note']}")]
        final_marker = [order[i] for c, t, i in typed if FINAL_RE.search(f"{c['headline']} {c['note']}") and t == "regular_candidate"]
        types = {t for _, t, _ in typed}
        evidence = []
        if long_runs:
            cls = "serialization_candidate"
            evidence.append(f"連続掲載ラン{len(long_runs)}本(最長{max(map(len, long_runs))}号)")
        elif new_marker and len([x for x in idx_reg if x > new_marker[0]]) >= 2:
            cls = "serialization_candidate"
            evidence.append("新連載表記")
        elif types == {"one_shot"} or (len(idx_all) <= 2 and (len(idx_all) == 1 or idx_all[1] - idx_all[0] <= 1)):
            cls = "one_shot_candidate"
            evidence.append("読切表記のみ" if types == {"one_shot"} else f"掲載{len(idx_all)}号のみ")
        elif types == {"special"}:
            cls = "special_or_project"
            evidence.append("番外編/特別編/出張等の表記のみ")
        else:
            cls = "unclassified"
            evidence.append(f"掲載{len(idx_all)}号・連続ラン条件を満たさない")
        if new_marker:
            evidence.append("新連載表記あり")
        if final_marker:
            evidence.append("最終回表記あり")
        raw_titles = sorted({c["title"] for c in cs})
        creators = sorted({c["creator"] for c in cs if c["creator"]})
        first_app, last_app = issues[idx_all[0]]["issue_id"], issues[idx_all[-1]]["issue_id"]
        longest = max(map(len, runs)) if runs else 0
        status = "possible_serialization" if cls == "serialization_candidate" else "unresolved"
        rule = {"serialization_candidate": f"consecutive_run>={RUN_MIN}(gap<={MAX_GAP}) or new_serial_marker+2",
                "one_shot_candidate": "one_shot_marker_only or <=2 consecutive issues",
                "special_or_project": "special_marker_only", "unclassified": "no_rule_matched"}[cls]
        queue = []
        if cls == "unclassified":
            queue.append("unclassified")
        if cls == "serialization_candidate" and longest <= BOUNDARY_RUN_MAX and not new_marker:
            queue.append(f"boundary_run_{longest}")
        if cls != "serialization_candidate" and new_marker:
            queue.append("new_serial_marker_without_run")
        if cls == "one_shot_candidate" and types != {"one_shot"}:
            queue.append("short_appearance_no_one_shot_marker")
        cand_rows.append({"candidate_id": mid(key), "candidate_key": key, "raw_titles": " | ".join(raw_titles),
                          "creators": " | ".join(creators), "first_appearance_issue_id": first_app,
                          "last_appearance_issue_id": last_app, "issues_with_item": len(idx_all), "items": len(cs),
                          "longest_run": longest, "run_count": len(runs), "record_types": ";".join(sorted(types)),
                          "has_new_serial_marker": bool(new_marker), "has_final_marker": bool(final_marker),
                          "candidate_class": cls, "determination_status": status, "rule_applied": rule, "reason": cls,
                          "evidence": "；".join(evidence), "evidence_sources": sid, "confirmation_state": "unconfirmed",
                          "review_queue_reason": ";".join(queue) or None, "source_id": sid})
        if cls != "serialization_candidate":
            continue
        # serialization boundaries (candidate, unverified)
        if new_marker and (not long_runs or new_marker[0] <= long_runs[0][0]):
            fs, fs_basis = new_marker[0], "new_serial_marker"
        else:
            fs, fs_basis = long_runs[0][0], "consecutive_run_start"
        last_run = long_runs[-1] if long_runs else [x for x in idx_reg if x >= fs]
        reaches_end = any(has_contents[k] for k in range(last_run[-1] + 1, last_contents_idx + 1)) is False or \
            sum(1 for k in range(last_run[-1] + 1, last_contents_idx + 1) if has_contents[k]) <= MAX_GAP
        if final_marker and final_marker[-1] >= last_run[0] and not reaches_end:
            ls, ls_basis = final_marker[-1], "final_marker"
        elif reaches_end:
            ls, ls_basis = None, "source_contents_end_reached"
        else:
            ls, ls_basis = last_run[-1], "consecutive_run_end"
        m_id = mid(key)
        fsi = issues[fs]["issue_id"]
        lsi = issues[ls]["issue_id"] if ls is not None else None
        start = by_id[fsi]["timeline_date"]
        end = by_id[lsi]["timeline_date"] if lsi else None
        bases = {by_id[fsi]["timeline_date_basis"]} | ({by_id[lsi]["timeline_date_basis"]} if lsi else set())
        tl_basis = bases.pop() if len(bases) == 1 else "mixed:" + "/".join(sorted(bases))
        days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days if start and end and len(start) == len(end) == 10 and not tl_basis.startswith("mixed") else None
        reading = next((c["title_reading"] for c in cs if c["title_reading"]), None)
        canonical = collections.Counter(c["title"] for c in cs).most_common(1)[0][0]
        manga.append({
            "manga_id": m_id, "canonical_title": canonical, "title_reading": reading,
            "first_issue_id": fsi, "last_issue_id": lsi, "start_date": start, "end_date": end,
            "date_precision": "day" if start and len(start) == 10 else "unknown",
            "determination_status": "possible_serialization",
            "start_cover_date": by_id[fsi]["cover_date"], "end_cover_date": by_id[lsi]["cover_date"] if lsi else None,
            "start_release_date": by_id[fsi]["release_date"], "end_release_date": by_id[lsi]["release_date"] if lsi else None,
            "timeline_date_basis": tl_basis,
            "serialization_status": "unknown" if lsi is None else "ended_candidate",
            "serialization_type": "unknown", "elapsed_duration_days": days,
            "elapsed_duration_years": round(days / 365.2425, 2) if days is not None else None,
            "published_issue_count": len({i for _, t, i in typed if order[i] >= fs and (ls is None or order[i] <= ls)}),
            "primary_genre_id": None, "key_color": None, "verification_level": "U",
            "notes": "MADB目次のみからの候補判定（未検証）。" + "；".join(evidence), "last_verified_at": None,
            "first_appearance_issue_id": first_app, "first_serialization_issue_id": fsi,
            "last_serialization_issue_id": lsi, "last_appearance_issue_id": last_app,
            "first_serialization_basis": fs_basis, "last_serialization_basis": ls_basis,
            "candidate_class": cls, "creators": " | ".join(creators), "source_id": sid,
        })
        for n, (c, t, iid) in enumerate(typed, 1):
            pubs.append({"publication_id": f"{m_id}-{n:05d}", "manga_id": m_id, "issue_id": iid, "raw_title": c["title"],
                         "chapter_number": chapter_no(c["headline"]), "chapter_title": c["headline"] or None,
                         "publication_type": t, "page_start": c["page_start"], "source_id": sid,
                         "verification_status": "secondary_archive_contents", "madb_content_row_id": c["content_row_id"]})
        # periods: runs as regular_serialization candidates, gaps between runs as unknown (not hiatus)
        pn = 0
        for r_i, run in enumerate(long_runs or [last_run]):
            if run[-1] < fs:
                continue
            pn += 1
            a, b = max(run[0], fs), (run[-1] if ls is None or run[-1] <= ls else ls)
            periods.append({"period_id": f"{m_id}-P{pn:03d}", "manga_id": m_id, "period_type": "regular_serialization",
                            "start_issue_id": issues[a]["issue_id"], "end_issue_id": issues[b]["issue_id"],
                            "start_date": issues[a]["timeline_date"], "end_date": issues[b]["timeline_date"],
                            "source_id": sid, "verification_status": "candidate_unverified", "basis": "consecutive_run",
                            "date_basis": f"{issues[a]['timeline_date_basis']}/{issues[b]['timeline_date_basis']}"})
            nxt = (long_runs or [last_run])[r_i + 1] if r_i + 1 < len(long_runs or [last_run]) else None
            if nxt:
                pn += 1
                periods.append({"period_id": f"{m_id}-P{pn:03d}", "manga_id": m_id, "period_type": "unknown",
                                "start_issue_id": issues[run[-1] + 1]["issue_id"], "end_issue_id": issues[nxt[0] - 1]["issue_id"],
                                "start_date": issues[run[-1] + 1]["timeline_date"], "end_date": issues[nxt[0] - 1]["timeline_date"],
                                "date_basis": f"{issues[run[-1] + 1]['timeline_date_basis']}/{issues[nxt[0] - 1]['timeline_date_basis']}",
                                "source_id": sid, "verification_status": "candidate_unverified",
                                "basis": "MADB目次に掲載記録なし（目次は未検証のため休載とは確定しない）"})

    # MADB 掲載パターンによる連載候補（D-014 以降、manga_master は Wikipedia 一覧ベースで build_wiki_master.py が生成）
    write_csv(MASTER / "madb_pattern_serialization.csv", manga, MANGA_FIELDS)
    write_csv(INTERIM / f"madb_pattern_publication_records__{sid}.csv", pubs, PUB_FIELDS)
    write_csv(INTERIM / f"madb_pattern_serialization_periods__{sid}.csv", periods, PERIOD_FIELDS)
    # 確定除外は一次資料等の根拠があるものだけ（現時点 0件）。機械分類の非連載候補は暫定除外として保持
    write_csv(MASTER / "excluded_candidates.csv", excluded, EXC_FIELDS)
    write_csv(MASTER / "all_candidates.csv", cand_rows, CAND_FIELDS)
    write_csv(MASTER / "serialization_candidates.csv",
              [r for r in cand_rows if r["determination_status"] in ("possible_serialization", "probable_serialization", "confirmed_serialization")], CAND_FIELDS)
    write_csv(MASTER / "classification_review_queue.csv", [r for r in cand_rows if r["review_queue_reason"]], CAND_FIELDS)
    write_csv(MASTER / "provisional_exclusions.csv",
              [r for r in cand_rows if r["candidate_class"] in ("one_shot_candidate", "special_or_project")], CAND_FIELDS)
    counts = collections.Counter(r["candidate_class"] for r in cand_rows)
    st_counts = collections.Counter(r["determination_status"] for r in cand_rows)
    q_counts = collections.Counter(q for r in cand_rows for q in (r["review_queue_reason"] or "").split(";") if q)
    write_json(REPORTS / "candidate_classification.json", {
        "source_id": sid, "reference_date": ref_date, "work_candidates": len(cand_rows),
        "by_class": dict(sorted(counts.items())),
        "note": "候補分類はMADB目次のみからの機械判定（未検証）。serialization_candidate の件数を正式連載作品数として扱わない。",
        "rules": {"RUN_MIN": RUN_MIN, "MAX_GAP": MAX_GAP},
        "manga_master_rows": len(manga), "publication_records": len(pubs), "serialization_periods": len(periods),
        "by_determination_status": dict(sorted(st_counts.items())),
        "review_queue": sum(1 for r in cand_rows if r["review_queue_reason"]),
        "review_queue_reasons": dict(sorted(q_counts.items())),
        "provisional_exclusions": sum(1 for r in cand_rows if r["candidate_class"] in ("one_shot_candidate", "special_or_project")),
        "excluded_candidates_confirmed": len(excluded),
    })
    print(f"candidates={len(cand_rows)} {dict(counts)} manga={len(manga)} pubs={len(pubs)} periods={len(periods)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
