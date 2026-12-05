"""Diff two MADB snapshots (same source lineage, NOT independent sources) at issue and contents level.

  python scripts/reconcile/diff_madb_versions.py --old MADB_DATASET_V1_1 --new MADB_DATASET_1_2_22
Outputs reports/madb_version_diff.md and reports/madb_version_diff.csv
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, REPORTS, madb_local_id, read_csv, write_csv  # noqa: E402

ISSUE_KEYS = ["label", "yearDisplayed", "monthDisplayed", "dayDisplayed", "issueNumberDisplayed", "issueNumberDisplayedCombined",
              "combinedIssue", "dateReleased", "datePublished", "totalVolumeNumber", "volumeNumber", "numberOfPages", "price"]
CONTENT_KEYS = ["genre", "title", "headline", "creator", "original_creator", "page_start", "page_end", "note"]


def load_issues(sid):
    out = {}
    for line in open(INTERIM / f"madb_jump_issues__{sid}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        out[madb_local_id(r["@id"])] = r
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    a = ap.parse_args()
    oi, ni = load_issues(a.old), load_issues(a.new)
    rows = []
    for i in sorted(set(ni) - set(oi)):
        rows.append({"entity": "issue", "madb_id": i, "change": "added", "field": "", "old": "", "new": ni[i].get("label")})
    for i in sorted(set(oi) - set(ni)):
        rows.append({"entity": "issue", "madb_id": i, "change": "removed", "field": "", "old": oi[i].get("label"), "new": ""})
    for i in sorted(set(oi) & set(ni)):
        for k in ISSUE_KEYS:
            ov, nv = oi[i].get(k), ni[i].get(k)
            if k == "label":
                continue  # label format changed between versions ("1983年 表示号数3" -> "1983.0 3")
            if str(ov) != str(nv):
                rows.append({"entity": "issue", "madb_id": i, "change": "modified", "field": k, "old": ov, "new": nv})
    # contents: exact multiset diff per issue on CONTENT_KEYS; leftover pairs sharing (page_start, genre)
    # one-to-one are reported as modifications, everything else as added/removed.
    oc = read_csv(INTERIM / f"madb_jump_contents__{a.old}.csv")
    nc = read_csv(INTERIM / f"madb_jump_contents__{a.new}.csv")
    tup = lambda c: tuple((c[f] or "") for f in CONTENT_KEYS)  # noqa: E731
    oi_c, ni_c = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for c in oc:
        oi_c[c["madb_issue_id"]][tup(c)] += 1
    for c in nc:
        ni_c[c["madb_issue_id"]][tup(c)] += 1
    for iss in sorted(set(oi_c) | set(ni_c)):
        rem = list((oi_c[iss] - ni_c[iss]).elements())
        add = list((ni_c[iss] - oi_c[iss]).elements())
        slot = lambda t: (t[CONTENT_KEYS.index("page_start")], t[CONTENT_KEYS.index("genre")])  # noqa: E731
        rs, as_ = collections.defaultdict(list), collections.defaultdict(list)
        for t in rem:
            rs[slot(t)].append(t)
        for t in add:
            as_[slot(t)].append(t)
        for sl in sorted(set(rs) | set(as_)):
            r_, a_ = rs.get(sl, []), as_.get(sl, [])
            if len(r_) == 1 and len(a_) == 1:
                for f, x, y in zip(CONTENT_KEYS, r_[0], a_[0]):
                    if x != y:
                        rows.append({"entity": "content", "madb_id": f"{iss}@p{sl[0]}", "change": "modified", "field": f, "old": x, "new": y})
            else:
                for t in r_:
                    rows.append({"entity": "content", "madb_id": f"{iss}@p{sl[0]}", "change": "removed", "field": "", "old": t[1], "new": ""})
                for t in a_:
                    rows.append({"entity": "content", "madb_id": f"{iss}@p{sl[0]}", "change": "added", "field": "", "old": "", "new": t[1]})
    write_csv(REPORTS / "madb_version_diff.csv", rows, ["entity", "madb_id", "change", "field", "old", "new"])
    cnt = collections.Counter((r["entity"], r["change"], r["field"]) for r in rows)
    L = [f"# MADB スナップショット差分: {a.old} → {a.new}（自動生成）\n",
         "同一資料（MADB）の版差であり、独立資料による照合ではない。\n",
         f"- 号レコード: 旧 {len(oi)} / 新 {len(ni)}",
         f"- 目次細目: 旧 {len(oc)} / 新 {len(nc)}\n",
         "| 対象 | 変更 | 項目 | 件数 |", "|---|---|---|---:|"]
    for (e, c, f), v in sorted(cnt.items()):
        L.append(f"| {e} | {c} | {f or '—'} | {v} |")
    added = [r for r in rows if r["entity"] == "issue" and r["change"] == "added"]
    if added:
        L.append("\n## 追加された号レコード\n")
        L += [f"- {r['madb_id']} {r['new']}" for r in added]
    L.append("\n細目の順序（seq_in_issue）は両版とも MADB の hasPart 列挙順で、版間で一致しないため比較対象外。")
    (REPORTS / "madb_version_diff.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(dict(cnt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
