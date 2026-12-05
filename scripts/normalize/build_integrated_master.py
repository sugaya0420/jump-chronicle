"""Integrated work master (D-014 hybrid, Gate 2 re-review).

Work list = Wikipedia serialization list  ∪  MADB-pattern serialization candidates not linked to any Wikipedia row.
Two separated stages:
  1. candidate search  : title-key / prefix / creator+period searches propose MADB candidates for each Wikipedia row
  2. ID determination  : explicit link rules accept or reject each proposal (data/master/work_candidate_links.csv);
                         manual judgments in data/corrections/work_judgments.csv (reason/evidence/date/author) override.
Contents used for appearance checks: MADB 目次 (≤2017-33) and, when present locally, Zebrack 目次 (2014-27〜).
Zebrack-derived publication rows are written only to data/interim (never committed).

Strict mode (JC_STRICT=1): missing inputs are errors instead of skips.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, ROOT, read_csv, write_csv, write_json  # noqa: E402
from scripts.lib.periods import segment_span  # noqa: E402
from scripts.normalize.build_phase4 import (MAX_GAP, MANGA_FIELDS, ONE_SHOT_RE, PERIOD_FIELDS, PUB_FIELDS,  # noqa: E402
                                            SPECIAL_RE, chapter_no, norm, rec_type)
from scripts.reconcile.reconcile_candidates import key, names  # noqa: E402

ZSID = "ZEBRACK_INDEX"
WINDOW = 104
EXTRA = ["edition_scope", "wiki_no", "wiki_section", "wiki_start_issue_id", "wiki_end_issue_id", "wiki_end_status", "wiki_notes",
         "madb_candidate_id", "start_issue_appearance", "end_issue_appearance", "check_sources", "scope_status", "review_flags"]
LINK_FIELDS = ["manga_id", "wiki_no", "candidate_id", "candidate_titles", "search_basis", "decision", "reason",
               "appearances_total", "appearances_in_span", "appearances_in_window", "creator_match"]
FV_FIELDS = ["manga_id", "field", "value", "check", "result", "sources", "note"]
JUDG_FIELDS = ["target_type", "target_id", "judgment", "related_wiki_no", "reason", "evidence", "decided_at", "decided_by"]


def strict() -> bool:
    return os.environ.get("JC_STRICT") == "1"


def creator_match(wn: set[str], cn: set[str]) -> bool:
    return bool(wn & cn) or any(a in b or b in a for a in wn for b in cn if len(a) >= 2 and len(b) >= 2)


def wid(title: str, start: str) -> str:
    return "W" + hashlib.sha1(f"{key(title)}|{start}".encode("utf-8")).hexdigest()[:10]


def edition_scope(w) -> str:
    n = (w["notes"] or "") + (w["end_raw"] or "")
    if w["section"] == "digital_only":
        return "digital_after_print" if "紙版連載より移行" in n else "digital_only"
    return "print_then_digital" if ("電子版限定" in n or "移行" in n and "＋" in n) else "print"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    sid = ap.parse_args().source_id
    wpath = INTERIM / "wikipedia_wsj_list.csv"
    zpath = INTERIM / "zebrack_contents.csv"
    if not wpath.exists():
        msg = "wikipedia list missing (data/raw/wikipedia not present)"
        if strict():
            print("ERROR:", msg); return 2
        print("skip:", msg); return 0
    if not zpath.exists() and strict() and os.environ.get("JC_PUBLIC_ONLY") != "1":
        print("ERROR: zebrack contents missing (local-only input; use JC_PUBLIC_ONLY=1 for a public-source build)"); return 2
    public_only = os.environ.get("JC_PUBLIC_ONLY") == "1"
    wiki = read_csv(wpath)
    issues = read_csv(MASTER / "issue_master.csv")
    # 合併号の後ろの号数で書かれた号（例 1975.04 = 1975年3・4合併号）を issue_id（前の号数）へ対応付け
    alias = {}
    for r in issues:
        if r["combined_issue_number"]:
            a, b = r["combined_issue_number"].split("-")
            for n in range(int(a), int(b) + 1):
                alias[f"JUMP-{int(r['issue_year']):04d}-{n:02d}"] = r["issue_id"]
    ids = {r["issue_id"] for r in issues}
    for w in wiki:
        for f in ("start_issue_id", "end_issue_id"):
            if w[f] and w[f] not in ids and w[f] in alias:
                w[f] = alias[w[f]]
    pos = {r["issue_id"]: i for i, r in enumerate(issues)}
    by_id = {r["issue_id"]: r for r in issues}
    by_madb = {m: r["issue_id"] for r in issues if r["madb_issue_ids"] for m in r["madb_issue_ids"].split(";")}
    cands = {c["candidate_id"]: c for c in read_csv(MASTER / "all_candidates.csv")}
    cand_by_norm = {c["candidate_key"]: c["candidate_id"] for c in cands.values()}
    cand_by_key = collections.defaultdict(set)
    for c in cands.values():
        for t in c["raw_titles"].split(" | "):
            cand_by_key[key(t)].add(c["candidate_id"])
    jpath = ROOT / "data/corrections/work_judgments.csv"
    judg = {(j["target_type"], j["target_id"]): j for j in read_csv(jpath)} if jpath.exists() else {}

    has_contents = collections.defaultdict(set)
    cand_rows = collections.defaultdict(list)          # candidate_id -> [(iid, sid, row)]
    for c in read_csv(INTERIM / f"madb_jump_contents__{sid}.csv"):
        iid = by_madb.get(c["madb_issue_id"])
        if not iid:
            continue
        has_contents[iid].add(sid)
        if c["genre"] == "マンガ作品":
            cid = cand_by_norm.get(norm(c["title"]))
            if cid:
                cand_rows[cid].append((iid, sid, c))
    zidx, z_tid = collections.defaultdict(list), collections.defaultdict(list)
    if zpath.exists() and not public_only:
        for z in read_csv(zpath):
            if z["parse_status"] != "ok" or z["issue_id"] not in pos:
                continue
            has_contents[z["issue_id"]].add(ZSID)
            zidx[key(z["title"])].append((z["issue_id"], ZSID, z))
            if z["zebrack_title_id"]:
                z_tid[z["zebrack_title_id"]].append((z["issue_id"], ZSID, z))
    last_ix = max((pos[i] for i in has_contents), default=-1)

    # ---------- stage 1+2: candidate search and link decision ----------
    # Pass order matters: exact titles first; a candidate already linked by exact title is not re-linked to another
    # work by prefix (series parts / spin-offs stay separate); creator+period is a fallback only for works with no link.
    links, linked = [], collections.defaultdict(list)
    exact_owner = collections.defaultdict(set)
    spans = {}
    for w in wiki:
        ws = pos.get(w["start_issue_id"])
        if ws is None:
            continue
        we = pos.get(w["end_issue_id"]) if w["end_status"] == "ended" else last_ix
        spans[w["wiki_no"]] = (ws, we if we is not None else last_ix, names(w["creator"]) | names(w["original_creator"]), key(w["title"]))

    def evaluate(w, cid, basis):
        ws, we, wn, _ = spans[w["wiki_no"]]
        c = cands[cid]
        app = sorted({pos[r[0]] for r in cand_rows[cid]})
        in_span = sum(1 for x in app if ws <= x <= we)
        in_win = sum(1 for x in app if ws - WINDOW <= x <= we + WINDOW)
        cm = creator_match(wn, names(c["creators"])) or not c["creators"]
        span_contents = sum(1 for k in range(ws, we + 1) if has_contents.get(issues[k]["issue_id"]))
        if basis == "exact_title":
            ok = (in_span > 0) or (in_win > 0 and cm)
            why = ("同名・期間内" + ("・作者一致" if cm else "・作者表記不一致（要確認）")) if ok else ("同名別作品候補（作者不一致・期間外）" if not cm else "期間外")
        elif basis == "title_prefix":
            if exact_owner.get(cid) - {w["wiki_no"]} if exact_owner.get(cid) else False:
                ok, why = False, "他作品（Wikipedia 別行）と同名一致済み。続編・外伝・別部の可能性（要確認）"
            else:
                ok = (in_span > 0 and cm) or (len(app) >= 4 and in_span >= 0.8 * len(app))
                why = ("表記ゆれ・期間内" + ("・作者一致" if cm else "・作者表記不一致（要確認）")) if ok else ("作者不一致" if not cm else "期間外")
        else:
            ok = cm and len(app) >= 4 and in_span >= 0.8 * len(app) and span_contents and in_span >= 0.5 * span_contents
            why = "表記が異なる（作者一致・連載期間の目次の過半に掲載）" if ok else "作者一致だが掲載期間の重なりが不十分"
        j = judg.get(("link", f"{w['wiki_no']}|{cid}"))
        if j:
            ok, why = j["judgment"] == "link", f"手動判定: {j['reason']}"
        links.append({"manga_id": wid(w["title"], w["start_issue_id"]), "wiki_no": w["wiki_no"], "candidate_id": cid,
                      "candidate_titles": c["raw_titles"], "search_basis": basis, "decision": "linked" if ok else "rejected",
                      "reason": why, "appearances_total": len(app), "appearances_in_span": in_span,
                      "appearances_in_window": in_win, "creator_match": cm})
        if ok:
            linked[w["wiki_no"]].append(cid)
        return ok

    for w in wiki:
        if w["wiki_no"] not in spans:
            continue
        for cid in sorted(cand_by_key.get(spans[w["wiki_no"]][3], ())):
            if evaluate(w, cid, "exact_title"):
                exact_owner[cid].add(w["wiki_no"])
    for w in wiki:
        if w["wiki_no"] not in spans:
            continue
        k0 = spans[w["wiki_no"]][3]
        for kk, cids in cand_by_key.items():
            if len(k0) >= 3 and len(kk) >= 3 and kk != k0 and (kk.startswith(k0) or k0.startswith(kk)):
                for cid in sorted(cids):
                    if cid not in linked[w["wiki_no"]]:
                        evaluate(w, cid, "title_prefix")
    any_linked = {cid for v in linked.values() for cid in v}
    for w in wiki:
        if w["wiki_no"] not in spans or linked.get(w["wiki_no"]):
            continue
        ws, we, wn, _ = spans[w["wiki_no"]]
        for cid, c in cands.items():
            if c["candidate_class"] == "serialization_candidate" and cid not in any_linked:
                a, b = pos[c["first_appearance_issue_id"]], pos[c["last_appearance_issue_id"]]
                if a <= we and b >= ws and creator_match(wn, names(c["creators"])):
                    evaluate(w, cid, "creator_and_period")
    auto_owned = {cid for v in linked.values() for cid in v}
    # manual same-work judgments for MADB-only candidates
    for (tt, tid), j in judg.items():
        if tt == "candidate" and j["judgment"] in ("same_work", "part_of_series") and j["related_wiki_no"]:
            if tid not in linked[j["related_wiki_no"]]:
                linked[j["related_wiki_no"]].append(tid)
    cand_owner = collections.defaultdict(list)
    for wno, cids in linked.items():
        for cid in cids:
            cand_owner[cid].append(wno)

    # ---------- build works ----------
    manga, pubs, periods, fv, flags_out = [], [], [], [], []
    row_owner = collections.defaultdict(list)

    def add_periods(m_id, fs_ix, end_ix, app_ix, stype, src_label):
        labels = []
        for k in range(fs_ix, end_ix + 1):
            iid = issues[k]["issue_id"]
            labels.append("P" if k in app_ix else ("A" if has_contents.get(iid) else "N"))
        for n, (kind, a, b) in enumerate(segment_span(labels, MAX_GAP), 1):
            A, B = issues[fs_ix + a], issues[fs_ix + b]
            ptype = {"serialization": "irregular_serialization" if stype == "irregular" else "regular_serialization",
                     "unknown_absent": "unknown", "unknown_no_contents": "unknown"}[kind]
            basis = {"serialization": "目次上の掲載が続く区間（候補）",
                     "unknown_absent": "目次に掲載記録なし（休載・非掲載とは確定しない）",
                     "unknown_no_contents": "目次データなし（掲載の有無は不明）"}[kind]
            periods.append({"period_id": f"{m_id}-P{n:03d}", "manga_id": m_id, "period_type": ptype,
                            "start_issue_id": A["issue_id"], "end_issue_id": B["issue_id"], "start_date": A["timeline_date"],
                            "end_date": B["timeline_date"], "source_id": src_label, "verification_status": "candidate_unverified",
                            "basis": basis, "date_basis": f"{A['timeline_date_basis']}/{B['timeline_date_basis']}"})

    def collect(w_title, wn, cids, ws, we):
        apps = [r for cid in cids for r in cand_rows[cid]]
        if ws is not None:
            apps = [r for r in apps if ws - WINDOW <= pos[r[0]] <= we + WINDOW or creator_match(wn, names(r[2].get("creator") or ""))]
        if zidx:
            k0 = key(w_title)
            keys = {k0} | {key(t) for cid in cids for t in cands[cid]["raw_titles"].split(" | ")}
            zs = [r for k in keys for r in zidx.get(k, [])]
            if not zs and len(k0) >= 3:
                zs = [r for zk, rs in zidx.items() if len(zk) >= 3 and zk.startswith(k0) for r in rs
                      if creator_match(wn, names(r[2]["credit"] or ""))]
            tids = {r[2]["zebrack_title_id"] for r in zs if r[2]["zebrack_title_id"]}
            zs += [r for t in tids for r in z_tid[t]]
            if ws is not None:
                zs = [r for r in zs if ws - WINDOW <= pos[r[0]] <= we + WINDOW or creator_match(wn, names(r[2]["credit"] or ""))]
            apps += zs
        seen, out = set(), []
        for r in sorted(apps, key=lambda r: (pos[r[0]], r[1], int(r[2].get("seq_in_issue") or r[2].get("seq") or 0))):
            ident = (r[1], r[2].get("content_row_id") or f"{r[2].get('zebrack_issue_id')}#{r[2].get('seq')}")
            if ident not in seen:
                seen.add(ident); out.append(r)
        return out

    def ptype_of(r):
        if r[1] == ZSID:
            t = r[2]["raw_title"]
            return "one_shot" if ONE_SHOT_RE.search(t) else "special" if SPECIAL_RE.search(t) else "regular_candidate"
        return rec_type(r[2])

    def emit_pubs(m_id, apps):
        for n, r in enumerate(apps, 1):
            iid, src, c = r
            ident = (src, c.get("content_row_id") or f"{c.get('zebrack_issue_id')}#{c.get('seq')}")
            row_owner[ident].append(m_id)
            if src == ZSID:
                pubs.append({"publication_id": f"{m_id}-{n:05d}", "manga_id": m_id, "issue_id": iid, "raw_title": c["raw_title"],
                             "chapter_number": None, "chapter_title": None, "publication_type": ptype_of(r),
                             "page_start": c["start_page"], "source_id": ZSID, "verification_status": "publisher_digital_contents",
                             "madb_content_row_id": None})
            else:
                pubs.append({"publication_id": f"{m_id}-{n:05d}", "manga_id": m_id, "issue_id": iid, "raw_title": c["title"],
                             "chapter_number": chapter_no(c["headline"]), "chapter_title": c["headline"] or None,
                             "publication_type": ptype_of(r), "page_start": c["page_start"], "source_id": src,
                             "verification_status": "secondary_archive_contents", "madb_content_row_id": c["content_row_id"]})

    for w in wiki:
        m_id = wid(w["title"], w["start_issue_id"] or w["wiki_no"])
        ws = pos.get(w["start_issue_id"])
        ended = w["end_status"] == "ended"
        we_list = pos.get(w["end_issue_id"]) if ended else None
        we = we_list if we_list is not None else last_ix
        wn = names(w["creator"]) | names(w["original_creator"])
        cids = linked.get(w["wiki_no"], [])
        apps = collect(w["title"], wn, cids, ws, we)
        app_ix_reg = {pos[r[0]] for r in apps if ptype_of(r) == "regular_candidate"}
        app_ix_all = {pos[r[0]] for r in apps}

        def appear(ix):
            if ix is None:
                return "not_applicable"
            if not has_contents.get(issues[ix]["issue_id"]):
                return "no_contents_data"
            return "present" if ix in app_ix_all else "absent"
        notes = w["notes"] if w["notes"] not in ("－", "") else ""
        stype = ("irregular" if "不定期" in (notes + w["end_raw"]) else "short_term_intensive" if "短期集中" in notes
                 else "biweekly" if "隔週" in notes else "unknown")
        sa = appear(ws)
        if ended:
            ea = appear(we_list)
        elif w["end_status"] == "ongoing":
            ea = appear(last_ix)
            if ea == "absent" and stype in ("irregular", "biweekly") and app_ix_all and max(app_ix_all) >= last_ix - 52:
                ea = "absent_latest_recent_irregular"
        else:
            ea = "not_applicable"
        if sa == "absent" or ea == "absent":
            status = "unresolved"
        elif sa == "present" and (ea == "present" or ea == "absent_latest_recent_irregular"):
            status = "probable_serialization"
        else:
            status = "possible_serialization"
        flags = []
        if len([c for c in cids if len(cand_owner[c]) > 1]):
            flags.append("candidate_shared_with_other_work")
        if any(l["wiki_no"] == w["wiki_no"] and l["decision"] == "linked" and not l["creator_match"] for l in links):
            flags.append("creator_mismatch")
        if ea == "absent_latest_recent_irregular":
            flags.append("ongoing_not_confirmed_irregular")
        s_row = issues[ws] if ws is not None else None
        e_row = issues[we_list] if we_list is not None else None
        start, end = (s_row or {}).get("timeline_date"), (e_row or {}).get("timeline_date")
        bases = {r["timeline_date_basis"] for r in (s_row, e_row) if r}
        tl = (bases.pop() if len(bases) == 1 else "mixed:" + "/".join(sorted(bases))) if bases else "unknown"
        days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days if start and end and len(start) == len(end) == 10 and not tl.startswith("mixed") else None
        fs, ls = w["start_issue_id"] or None, (w["end_issue_id"] if ended else None)
        manga.append({
            "manga_id": m_id, "canonical_title": w["title"], "title_reading": w["title_reading"],
            "first_issue_id": fs, "last_issue_id": ls, "start_date": start, "end_date": end,
            "date_precision": "day" if start and len(start) == 10 else "unknown",
            "serialization_status": {"ongoing": "ongoing_candidate", "ended": "ended_candidate"}.get(w["end_status"], "unknown"),
            "serialization_type": stype, "elapsed_duration_days": days,
            "elapsed_duration_years": round(days / 365.2425, 2) if days is not None else None,
            "published_issue_count": len([x for x in app_ix_all if ws is not None and ws <= x <= we]),
            "primary_genre_id": None, "key_color": None, "verification_level": "U",
            "notes": "作品一覧: Wikipedia（第4層）。開始・終了号の掲載を目次で照合（掲載の有無の確認であり、正式な連載開始・終了の確認ではない）。"
                     + (f" Wikipedia備考: {notes}" if notes else ""),
            "last_verified_at": None,
            "first_appearance_issue_id": issues[min(app_ix_all | ({ws} if ws is not None else set()))]["issue_id"] if (app_ix_all or ws is not None) else None,
            "first_serialization_issue_id": fs, "last_serialization_issue_id": ls,
            "last_appearance_issue_id": issues[max(app_ix_all | ({we_list} if we_list is not None else set()))]["issue_id"] if (app_ix_all or we_list is not None) else None,
            "first_serialization_basis": "wikipedia_list", "last_serialization_basis": "wikipedia_list" if ls else w["end_status"],
            "candidate_class": "listed_serialization", "creators": " | ".join(x for x in (w["creator"], w["original_creator"]) if x),
            "source_id": "WIKIPEDIA_WSJ_LIST", "determination_status": status,
            "start_cover_date": (s_row or {}).get("cover_date"), "end_cover_date": (e_row or {}).get("cover_date"),
            "start_release_date": (s_row or {}).get("release_date"), "end_release_date": (e_row or {}).get("release_date"),
            "timeline_date_basis": tl, "edition_scope": edition_scope(w),
            "wiki_no": w["wiki_no"], "wiki_section": w["section"], "wiki_start_issue_id": w["start_issue_id"],
            "wiki_end_issue_id": w["end_issue_id"], "wiki_end_status": w["end_status"], "wiki_notes": notes or None,
            "madb_candidate_id": ";".join(cids) or None, "start_issue_appearance": sa, "end_issue_appearance": ea,
            "check_sources": ";".join(sorted(set().union(*(has_contents.get(issues[x]["issue_id"], set()) for x in (ws, we_list) if x is not None)) or set())) or None,
            "scope_status": "in_scope_candidate", "review_flags": ";".join(flags) or None,
        })
        # field-level verification (separate from work-level verification_level)
        src_s = ";".join(sorted(has_contents.get(fs or "", set()))) or None
        fv.append({"manga_id": m_id, "field": "first_serialization_issue_id", "value": fs, "check": "appearance_in_contents",
                   "result": sa, "sources": src_s, "note": "掲載の有無のみ。正式な連載開始号かは未確認"})
        fv.append({"manga_id": m_id, "field": "first_serialization_issue_id", "value": fs, "check": "official_serialization_start",
                   "result": "not_verified", "sources": None, "note": "一次資料（本誌の新連載表記等）で未確認"})
        if ended:
            fv.append({"manga_id": m_id, "field": "last_serialization_issue_id", "value": ls, "check": "appearance_in_contents",
                       "result": ea, "sources": ";".join(sorted(has_contents.get(ls or "", set()))) or None, "note": "掲載の有無のみ"})
            fv.append({"manga_id": m_id, "field": "last_serialization_issue_id", "value": ls, "check": "official_serialization_end",
                       "result": "not_verified", "sources": None, "note": "最終回表記等で未確認"})
        elif w["end_status"] == "ongoing":
            fv.append({"manga_id": m_id, "field": "serialization_status", "value": "ongoing", "check": "appears_in_latest_issue",
                       "result": ea, "sources": ";".join(sorted(has_contents.get(issues[last_ix]["issue_id"], set()))),
                       "note": "不定期・隔週の直近掲載は連載継続の確定根拠にしない" if ea.startswith("absent_latest") else None})
        apps_sorted = apps
        emit_pubs(m_id, apps_sorted)
        if ws is not None:
            reg_ix = {x for x in app_ix_reg if ws <= x <= we}
            add_periods(m_id, ws, we, reg_ix, stype, "WIKIPEDIA_WSJ_LIST+contents")

    # MADB-only serialization candidates -> integrated candidate rows (never auto-promoted)
    owned = set(cand_owner)
    madb_only = []
    for cid, c in cands.items():
        if c["candidate_class"] != "serialization_candidate" or cid in auto_owned:
            continue
        j = judg.get(("candidate", cid))
        jtype = j["judgment"] if j else "not_judged"
        madb_only.append({"candidate_id": cid, "titles": c["raw_titles"], "creators": c["creators"],
                          "first_appearance_issue_id": c["first_appearance_issue_id"], "last_appearance_issue_id": c["last_appearance_issue_id"],
                          "issues_with_item": c["issues_with_item"], "longest_run": c["longest_run"],
                          "judgment": jtype, "related_wiki_no": (j or {}).get("related_wiki_no"),
                          "reason": (j or {}).get("reason"), "evidence": (j or {}).get("evidence"),
                          "decided_at": (j or {}).get("decided_at"), "decided_by": (j or {}).get("decided_by")})
        if jtype in ("special_or_project", "not_manga_work") or cid in owned:
            continue
        apps = sorted(cand_rows[cid], key=lambda r: pos[r[0]])
        app_ix = {pos[r[0]] for r in apps}
        m_id = cid
        manga.append({f: None for f in MANGA_FIELDS + EXTRA} | {
            "manga_id": m_id, "canonical_title": c["raw_titles"].split(" | ")[0], "first_appearance_issue_id": c["first_appearance_issue_id"],
            "last_appearance_issue_id": c["last_appearance_issue_id"], "candidate_class": "madb_only_serialization_candidate",
            "creators": c["creators"], "source_id": sid, "determination_status": "unresolved", "verification_level": "U",
            "serialization_status": "unknown", "serialization_type": "unknown", "edition_scope": "print", "date_precision": "unknown",
            "timeline_date_basis": "unknown", "madb_candidate_id": cid, "scope_status": "needs_individual_judgment",
            "notes": f"MADB 掲載パターンのみの連載候補（Wikipedia 一覧に該当なし）。個別判定: {jtype}",
            "review_flags": "madb_only_candidate", "published_issue_count": len(app_ix)})
        emit_pubs(m_id, apps)

    # multi-assigned publication rows
    multi = [(ident, owners) for ident, owners in row_owner.items() if len(set(owners)) > 1]
    for ident, owners in multi:
        flags_out.append({"manga_id": ";".join(sorted(set(owners))), "category": "publication_row_assigned_to_multiple_works",
                          "detail": f"{ident[0]}:{ident[1]}"})

    if public_only:
        cnt = collections.Counter(m["determination_status"] for m in manga)
        write_json(REPORTS / "public_only_build_summary.json", {
            "build_mode": "public_only (MADB + Wikipedia; Zebrack excluded)", "manga_master_rows": len(manga),
            "by_determination_status": dict(sorted(cnt.items())),
            "start_end_appearance": dict(collections.Counter(f"{m['start_issue_appearance']}/{m['end_issue_appearance']}"
                                                              for m in manga if m["source_id"] == "WIKIPEDIA_WSJ_LIST")),
            "publication_records_madb": sum(1 for p in pubs if p["source_id"] == sid),
            "note": "公開資料だけで再計算した結果。リポジトリの master はゼブラック照合を含むローカルビルドの結果"})
        print(f"public-only build: {dict(cnt)} (masters not overwritten)")
        return 0
    fields = MANGA_FIELDS + [f for f in EXTRA if f not in MANGA_FIELDS]
    write_csv(MASTER / "manga_master.csv", manga, fields)
    stored = [p for p in pubs if p["source_id"] != ZSID]
    local = [p for p in pubs if p["source_id"] == ZSID]
    write_csv(MASTER / "publication_records.csv", stored, PUB_FIELDS)
    write_csv(INTERIM / "publication_records_zebrack.csv", local, PUB_FIELDS)
    write_csv(MASTER / "serialization_periods.csv", periods, PERIOD_FIELDS)
    write_csv(MASTER / "work_candidate_links.csv", links, LINK_FIELDS)
    write_csv(MASTER / "field_verifications.csv", fv, FV_FIELDS)
    write_csv(ROOT / "reports/madb_only_serialization_judgments.csv", madb_only,
              ["candidate_id", "titles", "creators", "first_appearance_issue_id", "last_appearance_issue_id", "issues_with_item",
               "longest_run", "judgment", "related_wiki_no", "reason", "evidence", "decided_at", "decided_by"])
    write_csv(REPORTS / "work_link_flags.csv", flags_out, ["manga_id", "category", "detail"])
    pairs = {(p["manga_id"], p["issue_id"]) for p in pubs}
    cnt = collections.Counter(m["determination_status"] for m in manga)
    write_json(REPORTS / "wiki_master_summary.json", {
        "work_list_sources": ["WIKIPEDIA_WSJ_LIST", f"{sid} (MADB-only serialization candidates)"],
        "contents_sources": [sid] + ([ZSID] if zidx else []), "build_mode": "public_only" if public_only else "local_with_zebrack",
        "manga_master_rows": len(manga),
        "from_wikipedia": sum(1 for m in manga if m["source_id"] == "WIKIPEDIA_WSJ_LIST"),
        "madb_only_candidates_in_master": sum(1 for m in manga if m["candidate_class"] == "madb_only_serialization_candidate"),
        "madb_only_serialization_candidates_total": len(madb_only),
        "edition_scope": dict(collections.Counter(m["edition_scope"] for m in manga)),
        "by_determination_status": dict(sorted(cnt.items())),
        "start_end_appearance": {f"{a}/{b}": v for (a, b), v in sorted(collections.Counter(
            (m["start_issue_appearance"], m["end_issue_appearance"]) for m in manga if m["source_id"] == "WIKIPEDIA_WSJ_LIST").items())},
        "publication_records": {
            "madb_derived": sum(1 for p in pubs if p["source_id"] == sid),
            "zebrack_derived": len(local),
            "unique_work_issue_pairs": len(pairs),
            "stored_in_repository": len(stored),
            "local_only_not_committed": len(local),
        },
        "candidate_links": dict(collections.Counter(f"{l['search_basis']}:{l['decision']}" for l in links)),
        "candidates_linked_to_multiple_works": sum(1 for v in cand_owner.values() if len(v) > 1),
        "publication_rows_assigned_to_multiple_works": len(multi),
        "serialization_periods": len(periods), "field_verifications": len(fv),
        "issues_with_contents": {s: sum(1 for v in has_contents.values() if s in v) for s in [sid, ZSID]},
        "note": "全件 verification_level U。行数を確定した連載作品数として扱わない。",
    })
    print(f"integrated master={len(manga)} {dict(cnt)} pubs stored={len(stored)} local={len(local)} periods={len(periods)} madb_only={len(madb_only)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
