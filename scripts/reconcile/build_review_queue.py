"""Work-level review queue: merge every per-finding category into one row per work (deduplicated by work ID)."""
from __future__ import annotations

import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import MASTER, REPORTS, read_csv, write_csv, write_json  # noqa: E402


def main() -> int:
    mp = MASTER / "manga_master.csv"
    rp = REPORTS / "source_reconciliation.csv"
    if not mp.exists() or not rp.exists():
        print("skip: inputs missing")
        return 0
    manga = read_csv(mp)
    by_wiki = {m["wiki_no"]: m["manga_id"] for m in manga if m["wiki_no"]}
    by_cand = {}
    for m in manga:
        for c in (m["madb_candidate_id"] or "").split(";"):
            if c:
                by_cand[c] = m["manga_id"]
    title = {m["manga_id"]: m["canonical_title"] for m in manga}
    cats = collections.defaultdict(set)
    details = collections.defaultdict(list)
    # madb_only_other: 読切等の候補（classification_review_queue で管理）。wiki_only_outside: MADB 目次範囲外というだけで
    # 問題ではない（ゼブラック照合は status に反映）。madb_only_serialization: 統合マスターの個別判定表で管理
    skip = {"madb_only_other_candidate", "wiki_only_outside_madb_contents_range", "madb_only_serialization_candidate"}
    for f in read_csv(rp):
        if f["category"] in skip:
            continue
        mid = by_wiki.get(f["wiki_no"]) or by_cand.get(f["candidate_id"])
        if not mid:
            continue
        cats[mid].add(f["category"])
        details[mid].append(f"{f['category']}: {f['detail']}")
    for m in manga:
        if m["determination_status"] != "probable_serialization":
            cats[m["manga_id"]].add(f"status_{m['determination_status']}")
        for fl in (m["review_flags"] or "").split(";"):
            if fl:
                cats[m["manga_id"]].add(f"flag_{fl}")
    rows = [{"manga_id": k, "canonical_title": title[k], "categories": ";".join(sorted(v)), "category_count": len(v),
             "details": " | ".join(details[k])[:1000]} for k, v in sorted(cats.items(), key=lambda kv: (-len(kv[1]), title[kv[0]]))]
    write_csv(REPORTS / "work_review_queue.csv", rows, ["manga_id", "canonical_title", "categories", "category_count", "details"])
    cnt = collections.Counter(c for v in cats.values() for c in v)
    write_json(REPORTS / "work_review_queue_summary.json", {"works_needing_review": len(rows), "by_category_works": dict(sorted(cnt.items())),
                                                             "note": "カテゴリ別件数は作品単位。1作品が複数カテゴリに該当しうる"})
    print(f"works needing review={len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
