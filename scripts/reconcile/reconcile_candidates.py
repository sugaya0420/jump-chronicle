"""Reconcile MADB-derived work candidates (all_candidates.csv) with the Wikipedia serialization list.

Outputs (all generated; never hand-edit):
  data/master/work_union.csv            union of works across sources (one row per matched pair or singleton)
  reports/source_reconciliation.csv     one row per finding (category + detail)
  reports/source_reconciliation.json    counts per category
Wikipedia is layer 4 and is not a specialist source: a match does NOT upgrade determination_status
(probable_* needs an independent specialist source; confirmed_* needs a primary source). See docs/decisions.md D-013.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, read_csv, write_csv, write_json  # noqa: E402

SYM = re.compile(r"[\s!！?？・\-－‐―ー〜~:：、。，,.'\"「」『』()（）\[\]［］＆&♥☆★◆○●×xX/／]")


def key(t: str) -> str:
    return SYM.sub("", unicodedata.normalize("NFKC", t or "").lower())


def names(s: str) -> set[str]:
    out = set()
    for part in re.split(r"[|/／・,、（）()]|漫画|原作|作画|構成|監修", s or ""):
        p = re.sub(r"\s+", "", unicodedata.normalize("NFKC", part)).strip("※⇒")
        if len(p) >= 2:
            out.add(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    sid = ap.parse_args().source_id
    wiki_path = INTERIM / "wikipedia_wsj_list.csv"
    if not wiki_path.exists():
        import os
        if os.environ.get("JC_STRICT") == "1":
            print("ERROR: wikipedia list not available (strict mode)")
            return 2
        print("wikipedia list not available; skip")
        return 0
    issues = read_csv(MASTER / "issue_master.csv")
    pos = {r["issue_id"]: i for i, r in enumerate(issues)}
    last_contents = max(i for i, r in enumerate(issues) if r["contents_available"] == "True")
    last_contents_id = issues[last_contents]["issue_id"]
    cands = read_csv(MASTER / "all_candidates.csv")
    manga = {m["manga_id"]: m for m in read_csv(MASTER / "madb_pattern_serialization.csv")}
    wiki = read_csv(wiki_path)

    by_key = collections.defaultdict(list)
    for c in cands:
        for t in c["raw_titles"].split(" | "):
            by_key[key(t)].append(c)
    findings, union, matched_c = [], [], collections.defaultdict(list)

    def f(cat, w, c, detail):
        findings.append({"category": cat, "wiki_no": w["wiki_no"] if w else None, "wiki_title": w["title"] if w else None,
                         "candidate_id": c["candidate_id"] if c else None, "madb_titles": c["raw_titles"] if c else None,
                         "detail": detail})

    for w in wiki:
        k = key(w["title"])
        wn_all = names(w["creator"]) | names(w["original_creator"])
        hits = {}
        for c in by_key.get(k, []):
            cn = names(c["creators"])
            far = (w["start_issue_id"] in pos and abs(pos[w["start_issue_id"]] - pos[c["first_appearance_issue_id"]]) > 52)
            if cn and not (wn_all & cn) and not any(a in b or b in a for a in wn_all for b in cn) and far:
                f("same_title_different_work_candidate", w, c, f"同名だが作者不一致かつ時期が離れている wiki={w['start_issue_id']} madb={c['first_appearance_issue_id']}")
                continue
            hits[c["candidate_id"]] = c
        mtype = "exact_normalized" if hits else None
        if not hits and len(k) >= 3:
            for kk, cs in by_key.items():
                if len(kk) >= 3 and (kk.startswith(k) or k.startswith(kk) or difflib.SequenceMatcher(None, k, kk).ratio() >= 0.88):
                    wn = names(w["creator"]) | names(w["original_creator"])
                    for c in cs:
                        if wn & names(c["creators"]):
                            hits[c["candidate_id"]] = c
            mtype = "title_variant" if hits else None
        start_in_range = w["start_issue_id"] in pos and pos[w["start_issue_id"]] <= last_contents
        if not hits and start_in_range:
            # 表記が大きく異なる（カタカナ/英字など）場合: 作者一致 + 掲載期間の重なりで候補を出す
            ws = pos[w["start_issue_id"]]
            we = pos.get(w["end_issue_id"], last_contents) if w["end_status"] == "ended" else last_contents
            for c in cands:
                cn = names(c["creators"])
                if not (wn_all & cn or any(a in b or b in a for a in wn_all for b in cn if len(a) >= 3 and len(b) >= 3)):
                    continue
                cs_, ce_ = pos[c["first_appearance_issue_id"]], pos[c["last_appearance_issue_id"]]
                ov = min(we, ce_) - max(ws, cs_) + 1
                if ov > 0 and int(c["issues_with_item"]) >= 2 and ov >= 0.5 * (min(we, last_contents) - ws + 1):
                    hits[c["candidate_id"]] = c
            mtype = "creator_and_period" if hits else None
        if not hits:
            cat = "wiki_only_in_madb_contents_range" if start_in_range else "wiki_only_outside_madb_contents_range"
            f(cat, w, None, f"start={w['start_issue_id']} end={w['end_issue_id'] or w['end_status']}")
            union.append({"union_id": f"U-W{w['wiki_no']}", "wiki_no": w["wiki_no"], "candidate_id": None, "title": w["title"],
                          "match_type": None, "in_wikipedia": True, "in_madb": False, "wiki_section": w["section"],
                          "candidate_class": None, "determination_status": None, "wiki_start_issue_id": w["start_issue_id"],
                          "wiki_end_issue_id": w["end_issue_id"], "wiki_end_status": w["end_status"],
                          "madb_first_serialization_issue_id": None, "madb_last_serialization_issue_id": None})
            continue
        if len(hits) > 1:
            f("duplicate_or_series_merge_candidate", w, None, "Wikipedia 1行に MADB 候補が複数: " + " / ".join(c["raw_titles"] for c in hits.values()))
        for c in hits.values():
            matched_c[c["candidate_id"]].append(w)
            if mtype in ("title_variant", "creator_and_period"):
                f("title_mismatch", w, c, "表記ゆれ候補（作者一致）" if mtype == "title_variant" else "表記が異なる（作者一致・掲載期間が重なる）")
            wn, cn = names(w["creator"]) | names(w["original_creator"]), names(c["creators"])
            if cn and not (wn & cn) and not any(a in b or b in a for a in wn for b in cn):
                f("creator_mismatch", w, c, f"wiki={sorted(wn)} madb={sorted(cn)}")
            m = next((m for m in manga.values() if m["manga_id"] == c["candidate_id"]), None)
            ms = (m or {}).get("first_serialization_issue_id") or c["first_appearance_issue_id"]
            me = (m or {}).get("last_serialization_issue_id") if m else c["last_appearance_issue_id"]
            if w["start_issue_id"] and ms and w["start_issue_id"] != ms and start_in_range:
                f("start_issue_mismatch", w, c, f"wiki={w['start_issue_id']} madb={ms}（{'連載候補の連載開始' if m else '初掲載'}）")
            if w["end_issue_id"] and w["end_issue_id"] in pos and pos[w["end_issue_id"]] <= last_contents:
                if me and w["end_issue_id"] != me:
                    f("end_issue_mismatch", w, c, f"wiki={w['end_issue_id']} madb={me}")
                elif not me and m:
                    f("end_issue_mismatch", w, c, f"wiki={w['end_issue_id']} madb=未判定（目次終端まで掲載扱い）")
            if c["candidate_class"] != "serialization_candidate":
                f("matches_provisional_exclusion", w, c, f"MADB側の分類={c['candidate_class']} 掲載{c['issues_with_item']}号 最長ラン{c['longest_run']}")
            union.append({"union_id": f"U-W{w['wiki_no']}-{c['candidate_id']}", "wiki_no": w["wiki_no"], "candidate_id": c["candidate_id"],
                          "title": w["title"], "match_type": mtype, "in_wikipedia": True, "in_madb": True, "wiki_section": w["section"],
                          "candidate_class": c["candidate_class"], "determination_status": c["determination_status"],
                          "wiki_start_issue_id": w["start_issue_id"], "wiki_end_issue_id": w["end_issue_id"], "wiki_end_status": w["end_status"],
                          "madb_first_serialization_issue_id": (m or {}).get("first_serialization_issue_id"),
                          "madb_last_serialization_issue_id": (m or {}).get("last_serialization_issue_id")})
    for c in cands:
        if len(matched_c.get(c["candidate_id"], [])) > 1:
            f("duplicate_or_series_merge_candidate", None, c, "MADB 候補1件に Wikipedia 行が複数: " + " / ".join(f"{w['wiki_no']}:{w['title']}" for w in matched_c[c["candidate_id"]]))
        if c["candidate_id"] in matched_c:
            continue
        cat = "madb_only_serialization_candidate" if c["candidate_class"] == "serialization_candidate" else "madb_only_other_candidate"
        f(cat, None, c, f"{c['candidate_class']} 掲載{c['issues_with_item']}号 {c['first_appearance_issue_id']}〜{c['last_appearance_issue_id']}")
        union.append({"union_id": f"U-M{c['candidate_id']}", "wiki_no": None, "candidate_id": c["candidate_id"],
                      "title": c["raw_titles"].split(" | ")[0], "match_type": None, "in_wikipedia": False, "in_madb": True,
                      "wiki_section": None, "candidate_class": c["candidate_class"], "determination_status": c["determination_status"],
                      "wiki_start_issue_id": None, "wiki_end_issue_id": None, "wiki_end_status": None,
                      "madb_first_serialization_issue_id": manga.get(c["candidate_id"], {}).get("first_serialization_issue_id"),
                      "madb_last_serialization_issue_id": manga.get(c["candidate_id"], {}).get("last_serialization_issue_id")})
    union_fields = list(union[0].keys())
    write_csv(MASTER / "work_union.csv", union, union_fields)
    write_csv(REPORTS / "source_reconciliation.csv", findings, ["category", "wiki_no", "wiki_title", "candidate_id", "madb_titles", "detail"])
    cnt = collections.Counter(x["category"] for x in findings)
    both_w = {u["wiki_no"] for u in union if u["in_wikipedia"] and u["in_madb"]}
    both_c = {u["candidate_id"] for u in union if u["in_wikipedia"] and u["in_madb"]}
    summary = {
        "source_a": sid, "source_b": "WIKIPEDIA_WSJ_LIST", "madb_contents_last_issue": last_contents_id,
        "wikipedia_rows": len(wiki), "madb_candidates": len(cands), "union_rows": len(union),
        "wiki_rows_matched": len(both_w), "madb_candidates_matched": len(both_c),
        "madb_serialization_candidates_matched": sum(1 for c in cands if c["candidate_id"] in both_c and c["candidate_class"] == "serialization_candidate"),
        "categories": dict(sorted(cnt.items())),
        "note": "Wikipedia は第4層（一般百科事典）。一致しても判定状態は上げない。両資料の一致は独立資料との照合件数として報告するが、一次資料確認ではない。",
    }
    write_json(REPORTS / "source_reconciliation.json", summary)
    print(f"union={len(union)} wiki_matched={len(both_w)}/{len(wiki)} madb_matched={len(both_c)}/{len(cands)} {dict(cnt)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
