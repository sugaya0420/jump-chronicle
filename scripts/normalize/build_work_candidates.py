"""Phase 4 (preview): aggregate MADB contents items of genre 'マンガ作品' into work candidates.

This is an INTERIM candidate list, not manga_master: no serialization/one-shot classification, no merging of
title variants (only Unicode NFKC + whitespace normalisation), and no outside sources.

Outputs:
  data/interim/work_candidates__<sid>.csv
  reports/key_works_preview.md   test-case works from the spec §7.3, with per-issue presence
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, read_csv, write_csv  # noqa: E402

FIELDS = ["candidate_key", "raw_titles", "creators", "first_issue_id", "last_issue_id", "first_publication_date",
          "last_publication_date", "issues_with_item", "items", "issues_marked_yomikiri", "issues_marked_shinrensai",
          "source_id"]
KEY_WORKS = ["こちら葛飾区亀有公園前派出所", "ONE PIECE", "HUNTER×HUNTER", "男一匹ガキ大将", "ブラッククローバー", "ルリドラゴン"]


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKC", t or "")
    return re.sub(r"\s+", "", t)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    sid = ap.parse_args().source_id
    issues = read_csv(MASTER / "issue_master.csv")
    by_madb = {}
    for r in issues:
        for m in r["madb_issue_ids"].split(";"):
            by_madb[m] = r
    order = {r["issue_id"]: i for i, r in enumerate(issues)}
    items = [c for c in read_csv(INTERIM / f"madb_jump_contents__{sid}.csv") if c["genre"] == "マンガ作品"]
    groups = collections.defaultdict(list)
    for c in items:
        if c["madb_issue_id"] in by_madb:
            groups[norm(c["title"])].append(c)
    rows = []
    for key in sorted(groups):
        cs = groups[key]
        iss = sorted({by_madb[c["madb_issue_id"]]["issue_id"] for c in cs}, key=order.get)
        first, last = by_madb_lookup(issues, iss[0]), by_madb_lookup(issues, iss[-1])
        rows.append({
            "candidate_key": key, "raw_titles": " | ".join(sorted({c["title"] for c in cs})),
            "creators": " | ".join(sorted({c["creator"] for c in cs if c["creator"]})),
            "first_issue_id": iss[0], "last_issue_id": iss[-1],
            "first_publication_date": first["publication_date"], "last_publication_date": last["publication_date"],
            "issues_with_item": len(iss), "items": len(cs),
            "issues_marked_yomikiri": len({c["madb_issue_id"] for c in cs if "読切" in (c["note"] or "")}),
            "issues_marked_shinrensai": len({c["madb_issue_id"] for c in cs if "新連載" in (c["note"] or "")}),
            "source_id": sid,
        })
    write_csv(INTERIM / f"work_candidates__{sid}.csv", rows, FIELDS)

    # key works preview
    L = ["# 重点検証作品プレビュー（自動生成・MADB目次のみ・未検証）\n",
         f"データ: `{sid}`。MADB 目次細目でジャンル「マンガ作品」かつ作品名が完全一致（NFKC・空白除去）した号のみ。",
         "「非掲載」は目次細目がある号に当該作品が無いこと（MADB上）。目次細目が無い号は「不明」。休載確定ではない。\n"]
    with_contents = {r["issue_id"] for r in issues if r["contents_available"] == "True"}
    last_issue = issues[-1]["issue_id"]
    last_with_contents = [r["issue_id"] for r in issues if r["contents_available"] == "True"][-1]
    L.append(f"発行号マスターの収録範囲: {issues[0]['issue_id']}〜{last_issue}。目次細目がある最終号: {last_with_contents}。\n")
    for k in KEY_WORKS:
        cs = groups.get(norm(k), [])
        L.append(f"## {k}\n")
        if not cs:
            L.append(f"MADB（{sid}）の目次に該当なし。収録範囲は {issues[0]['issue_id']}〜{last_issue}。\n")
            continue
        iss = sorted({by_madb[c["madb_issue_id"]]["issue_id"] for c in cs}, key=order.get)
        span = issues[order[iss[0]]:order[iss[-1]] + 1]
        present = set(iss)
        absent = [r["issue_id"] for r in span if r["issue_id"] not in present and r["issue_id"] in with_contents]
        unknown = [r["issue_id"] for r in span if r["issue_id"] not in present and r["issue_id"] not in with_contents]
        multi = [i for i, n in collections.Counter(by_madb[c["madb_issue_id"]]["issue_id"] for c in cs).items() if n > 1]
        L.append(f"- MADB上の初出: {iss[0]}（{by_madb_lookup(issues, iss[0])['publication_date']}）")
        L.append(f"- MADB上の最終: {iss[-1]}（{by_madb_lookup(issues, iss[-1])['publication_date']}）"
                 + ("　※目次細目がある最終号と一致（以降はMADB目次未収録のため終了とは判断できない）" if iss[-1] == last_with_contents else ""))
        L.append(f"- 区間内の号数: {len(span)} / 掲載あり: {len(present)} / 非掲載(MADB目次上): {len(absent)} / 不明(目次なし): {len(unknown)}")
        L.append(f"- 同一号に複数項目: {len(multi)} 号 {multi[:10]}")
        L.append(f"- 作者表記: {sorted({c['creator'] for c in cs if c['creator']})}")
        L.append(f"- 初出号の見出し: {[c['headline'] for c in cs if by_madb[c['madb_issue_id']]['issue_id'] == iss[0]]}")
        if absent:
            L.append(f"- 非掲載号（先頭20）: {absent[:20]}")
        L.append("")
    (REPORTS / "key_works_preview.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"candidates={len(rows)} items={len(items)}")
    return 0


def by_madb_lookup(issues, iid):
    return next(r for r in issues if r["issue_id"] == iid)


if __name__ == "__main__":
    sys.exit(main())
