"""Build manga_master / publication_records / serialization_periods with the Wikipedia serialization list as the
work list (owner decision 2026-12-05: 「ウィキをもとに作成して、ゼブラックで確認する」), verified against issue
contents: MADB 目次 (layer 2, up to 2017-33) and Zebrack 目次 (publisher digital edition, 2014-27〜, if fetched).

Determination (docs/decisions.md D-014):
  probable_serialization : Wikipedia lists it AND contents show the work in the start issue AND in the end issue
                           (ongoing: in the latest issue that has contents data)
  unresolved             : contents data exist for the start or end issue but the work is NOT found there
  possible_serialization : Wikipedia lists it but start/end issues have no contents data to check
  confirmed_* is never assigned here (needs primary-source confirmation of the print edition).
Gaps inside a serialization where contents exist but the work is absent are period_type 'unknown' (never hiatus).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, read_csv, write_csv, write_json  # noqa: E402
from scripts.normalize.build_phase4 import (MAX_GAP, MANGA_FIELDS, PERIOD_FIELDS, PUB_FIELDS, ONE_SHOT_RE, SPECIAL_RE,  # noqa: E402
                                            chapter_no, rec_type)
from scripts.reconcile.reconcile_candidates import key, names  # noqa: E402

EXTRA = ["wiki_no", "wiki_section", "wiki_start_issue_id", "wiki_end_issue_id", "wiki_end_status", "wiki_notes",
         "madb_candidate_id", "start_issue_check", "end_issue_check", "check_sources", "scope_status"]


def mid(title: str, start: str) -> str:
    return "W" + hashlib.sha1(f"{key(title)}|{start}".encode("utf-8")).hexdigest()[:10]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    sid = ap.parse_args().source_id
    wpath = INTERIM / "wikipedia_wsj_list.csv"
    if not wpath.exists():
        print("wikipedia list not available; manga_master not rebuilt")
        return 0
    wiki = read_csv(wpath)
    issues = read_csv(MASTER / "issue_master.csv")
    pos = {r["issue_id"]: i for i, r in enumerate(issues)}
    by_id = {r["issue_id"]: r for r in issues}
    by_madb = {m: r["issue_id"] for r in issues if r["madb_issue_ids"] for m in r["madb_issue_ids"].split(";")}
    union = read_csv(MASTER / "work_union.csv")
    cands = {c["candidate_id"]: c for c in read_csv(MASTER / "all_candidates.csv")}
    link = collections.defaultdict(list)
    for u in union:
        if u["wiki_no"] and u["candidate_id"]:
            link[u["wiki_no"]].append(u["candidate_id"])

    # contents indexes: key -> list of (issue_id, source, row)
    idx = collections.defaultdict(list)
    has_contents = collections.defaultdict(set)  # issue_id -> sources with contents
    for c in read_csv(INTERIM / f"madb_jump_contents__{sid}.csv"):
        iid = by_madb.get(c["madb_issue_id"])
        if not iid:
            continue
        has_contents[iid].add(sid)
        if c["genre"] == "マンガ作品":
            idx[key(c["title"])].append((iid, sid, c))
    zpath = INTERIM / "zebrack_contents.csv"
    z_title_ids = collections.defaultdict(list)
    zsid = "ZEBRACK_INDEX"
    if zpath.exists():
        for z in read_csv(zpath):
            if z["parse_status"] != "ok" or z["issue_id"] not in pos:
                continue
            has_contents[z["issue_id"]].add(zsid)
            idx[key(z["title"])].append((z["issue_id"], zsid, z))
            if z["zebrack_title_id"]:
                z_title_ids[z["zebrack_title_id"]].append((z["issue_id"], zsid, z))
    zkeys = {k for k, v in idx.items() if any(a[1] == zsid for a in v)}
    last_with_contents = max((pos[i] for i in has_contents), default=-1)

    manga, pubs, periods = [], [], []
    for w in wiki:
        keys = {key(w["title"])} | {key(t) for cid in link.get(w["wiki_no"], []) for t in cands[cid]["raw_titles"].split(" | ")}
        apps = [a for k in keys for a in idx.get(k, [])]
        if not any(a[1] == zsid for a in apps) and zkeys:
            k0 = key(w["title"])
            wn0 = names(w["creator"]) | names(w["original_creator"])
            for zk in zkeys:
                if len(k0) >= 3 and len(zk) >= 3 and zk.startswith(k0):
                    for a in idx[zk]:
                        if a[1] == zsid and (wn0 & names(a[2]["credit"] or "") or any(x in (a[2]["credit"] or "") for x in wn0)):
                            apps.append(a)
        tids = {a[2]["zebrack_title_id"] for a in apps if a[1] == zsid and a[2].get("zebrack_title_id")}
        apps += [a for t in tids for a in z_title_ids[t]]
        seen, uniq = set(), []
        for a in sorted(apps, key=lambda a: (pos[a[0]], a[1], int(a[2].get("seq_in_issue") or a[2].get("seq") or 0))):
            ident = (a[0], a[1], a[2].get("content_row_id") or f"{a[2].get('zebrack_issue_id')}#{a[2].get('seq')}")
            if ident not in seen:
                seen.add(ident); uniq.append(a)
        apps = uniq
        # Wikipedia gives the start/end; limit appearance search to a plausible window to avoid same-title works
        ws = w["start_issue_id"] if w["start_issue_id"] in pos else None
        we = w["end_issue_id"] if w["end_issue_id"] in pos else None
        if ws:
            lo = pos[ws] - 104
            hi = (pos[we] if we else len(issues) - 1) + 104
            wn = names(w["creator"]) | names(w["original_creator"])

            def same_creator(a):
                cn = names(a[2].get("creator") or a[2].get("credit") or "")
                return bool(wn & cn) or any(x in y or y in x for x in wn for y in cn if len(x) >= 2 and len(y) >= 2)
            apps = [a for a in apps if lo <= pos[a[0]] <= hi or same_creator(a)]
        app_issues = sorted({a[0] for a in apps}, key=pos.get)

        def check(iid):
            if not iid:
                return "not_applicable"
            if not has_contents.get(iid):
                return "no_contents_data"
            return "present" if iid in app_issues else "absent"
        sc = check(ws)
        if w["end_status"] == "ongoing":
            latest = issues[last_with_contents]["issue_id"] if last_with_contents >= 0 else None
            ec = check(latest) if latest and (not ws or pos[latest] >= pos[ws]) else "no_contents_data"
            notes_all = (w["notes"] or "") + (w["end_raw"] or "")
            if ec == "absent" and any(t in notes_all for t in ("不定期", "隔週")) and app_issues \
                    and pos[app_issues[-1]] >= last_with_contents - 52:
                ec = "present_recent_irregular"  # 不定期・隔週連載: 直近52号以内に掲載あり
        else:
            ec = check(we)
        if sc == "absent" or ec == "absent":
            status = "unresolved"
        elif sc == "present" and ec in ("present", "present_recent_irregular"):
            status = "probable_serialization"
        else:
            status = "possible_serialization"
        scope = "in_scope_candidate" if w["section"] == "print" else "needs_review_digital_only"
        if scope != "in_scope_candidate":
            status = "unresolved"
        m_id = mid(w["title"], w["start_issue_id"] or w["wiki_no"])
        fs, ls = ws, (we if w["end_status"] == "ended" else None)
        s_row, e_row = by_id.get(fs) if fs else None, by_id.get(ls) if ls else None
        start, end = (s_row or {}).get("timeline_date"), (e_row or {}).get("timeline_date")
        bases = {r["timeline_date_basis"] for r in (s_row, e_row) if r}
        tl_basis = (bases.pop() if len(bases) == 1 else "mixed:" + "/".join(sorted(bases))) if bases else "unknown"
        days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days if start and end and len(start) == len(end) == 10 and not tl_basis.startswith("mixed") else None
        notes = w["notes"] if w["notes"] not in ("－", "") else ""
        stype = ("irregular" if "不定期" in (notes + w["end_raw"]) else "short_term_intensive" if "短期集中" in notes
                 else "biweekly" if "隔週" in notes else "unknown")
        creators = " | ".join(x for x in (w["creator"], w["original_creator"]) if x)
        manga.append({
            "manga_id": m_id, "canonical_title": w["title"], "title_reading": w["title_reading"],
            "first_issue_id": fs, "last_issue_id": ls, "start_date": start, "end_date": end,
            "date_precision": "day" if start and len(start) == 10 else "unknown",
            "serialization_status": {"ongoing": "ongoing_candidate", "ended": "ended_candidate"}.get(w["end_status"], "unknown"),
            "serialization_type": stype, "elapsed_duration_days": days,
            "elapsed_duration_years": round(days / 365.2425, 2) if days is not None else None,
            "published_issue_count": len([i for i in app_issues if fs and pos[i] >= pos[fs] and (not ls or pos[i] <= pos[ls])]),
            "primary_genre_id": None, "key_color": None, "verification_level": "U",
            "notes": "作品一覧は Wikipedia（第4層）。開始号・終了号の掲載を目次（MADB/ゼブラック）で照合。" + (f" Wikipedia備考: {notes}" if notes else ""),
            "last_verified_at": None,
            # 初掲載・最終掲載 = 目次で観測した掲載と Wikipedia の開始号・終了号のうち最も早い/遅い号
            "first_appearance_issue_id": min([i for i in app_issues + [fs] if i], key=pos.get, default=None),
            "first_serialization_issue_id": fs, "last_serialization_issue_id": ls,
            "last_appearance_issue_id": max([i for i in app_issues + [ls] if i], key=pos.get, default=None),
            "first_serialization_basis": "wikipedia_list", "last_serialization_basis": "wikipedia_list" if ls else w["end_status"],
            "candidate_class": "listed_serialization", "creators": creators, "source_id": "WIKIPEDIA_WSJ_LIST",
            "determination_status": status,
            "start_cover_date": (s_row or {}).get("cover_date"), "end_cover_date": (e_row or {}).get("cover_date"),
            "start_release_date": (s_row or {}).get("release_date"), "end_release_date": (e_row or {}).get("release_date"),
            "timeline_date_basis": tl_basis,
            "wiki_no": w["wiki_no"], "wiki_section": w["section"], "wiki_start_issue_id": w["start_issue_id"],
            "wiki_end_issue_id": w["end_issue_id"], "wiki_end_status": w["end_status"], "wiki_notes": notes or None,
            "madb_candidate_id": ";".join(link.get(w["wiki_no"], [])) or None, "start_issue_check": sc, "end_issue_check": ec,
            "check_sources": ";".join(sorted(has_contents.get(ws, set()) | has_contents.get(we or "", set()))) or None,
            "scope_status": scope,
        })
        for n, (iid, src, c) in enumerate(apps, 1):
            if src == zsid:
                t = "one_shot" if ONE_SHOT_RE.search(c["raw_title"]) else "special" if SPECIAL_RE.search(c["raw_title"]) else "regular_candidate"
                pubs.append({"publication_id": f"{m_id}-{n:05d}", "manga_id": m_id, "issue_id": iid, "raw_title": c["raw_title"],
                             "chapter_number": None, "chapter_title": None, "publication_type": t, "page_start": c["start_page"],
                             "source_id": zsid, "verification_status": "publisher_digital_contents", "madb_content_row_id": None})
            else:
                pubs.append({"publication_id": f"{m_id}-{n:05d}", "manga_id": m_id, "issue_id": iid, "raw_title": c["title"],
                             "chapter_number": chapter_no(c["headline"]), "chapter_title": c["headline"] or None,
                             "publication_type": rec_type(c), "page_start": c["page_start"], "source_id": src,
                             "verification_status": "secondary_archive_contents", "madb_content_row_id": c["content_row_id"]})
        # periods
        if fs:
            end_ix = pos[ls] if ls else min(last_with_contents, len(issues) - 1)
            pn = 1
            periods.append({"period_id": f"{m_id}-P{pn:03d}", "manga_id": m_id,
                            "period_type": "irregular_serialization" if stype == "irregular" else "regular_serialization",
                            "start_issue_id": fs, "end_issue_id": ls, "start_date": start, "end_date": end, "source_id": "WIKIPEDIA_WSJ_LIST",
                            "verification_status": "candidate_unverified", "basis": "wikipedia_list_start_end", "date_basis": tl_basis})
            have = set(app_issues)
            run = []
            for k in range(pos[fs], end_ix + 1):
                iid = issues[k]["issue_id"]
                if has_contents.get(iid) and iid not in have:
                    run.append(k)
                    continue
                if has_contents.get(iid) and run:
                    if len(run) > MAX_GAP:
                        pn += 1
                        a, b = issues[run[0]], issues[run[-1]]
                        periods.append({"period_id": f"{m_id}-P{pn:03d}", "manga_id": m_id, "period_type": "unknown",
                                        "start_issue_id": a["issue_id"], "end_issue_id": b["issue_id"], "start_date": a["timeline_date"],
                                        "end_date": b["timeline_date"], "source_id": "+".join(sorted(has_contents[a["issue_id"]])),
                                        "verification_status": "candidate_unverified",
                                        "basis": "目次に掲載記録なし（目次は未検証のため休載・非掲載とは確定しない）",
                                        "date_basis": f"{a['timeline_date_basis']}/{b['timeline_date_basis']}"})
                    run = []
    fields = MANGA_FIELDS + [f for f in EXTRA if f not in MANGA_FIELDS]
    write_csv(MASTER / "manga_master.csv", manga, fields)
    # ゼブラック由来の掲載記録は公開リポジトリに入れない（規約配慮）。照合結果のみ manga_master に残す
    write_csv(MASTER / "publication_records.csv", [p for p in pubs if p["source_id"] != zsid], PUB_FIELDS)
    write_csv(INTERIM / "publication_records_zebrack.csv", [p for p in pubs if p["source_id"] == zsid], PUB_FIELDS)
    write_csv(MASTER / "serialization_periods.csv", periods, PERIOD_FIELDS)
    cnt = collections.Counter(m["determination_status"] for m in manga)
    chk = collections.Counter((m["start_issue_check"], m["end_issue_check"]) for m in manga)
    write_json(REPORTS / "wiki_master_summary.json", {
        "work_list_source": "WIKIPEDIA_WSJ_LIST", "contents_sources": [sid] + ([zsid] if zpath.exists() else []),
        "manga_master_rows": len(manga), "print": sum(1 for m in manga if m["wiki_section"] == "print"),
        "digital_only": sum(1 for m in manga if m["wiki_section"] == "digital_only"),
        "by_determination_status": dict(sorted(cnt.items())),
        "start_end_checks": {f"{a}/{b}": v for (a, b), v in sorted(chk.items())},
        "publication_records": len(pubs), "serialization_periods": len(periods),
        "issues_with_contents": {s: sum(1 for v in has_contents.values() if s in v) for s in [sid, zsid]},
        "note": "manga_master は Wikipedia 一覧を作品リストとし、目次で開始号・終了号の掲載を照合したもの。全件 verification_level U。行数を確定した連載作品数として扱わない。",
    })
    print(f"manga_master(wiki)={len(manga)} {dict(cnt)} pubs={len(pubs)} periods={len(periods)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
