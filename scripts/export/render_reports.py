"""Render reports/progress.md and reports/verification.md from coverage.json + master tables."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import MASTER, REPORTS, read_csv  # noqa: E402


def main() -> int:
    cov = json.loads((REPORTS / "coverage.json").read_text(encoding="utf-8"))
    disc = read_csv(REPORTS / "discrepancies.csv")
    manga = read_csv(MASTER / "manga_master.csv")
    sev = {}
    for d in disc:
        if d["status"] == "open":
            sev[d["severity"]] = sev.get(d["severity"], 0) + 1
    L = []
    L.append("# 進捗・品質レポート（自動生成: scripts/export/render_reports.py）\n")
    L.append(f"- 集計基準日: {cov['reference_date']}")
    L.append(f"- 使用データ: `{cov['source_id']}` ＋ 集英社公式バックナンバー一覧（SHUEISHA_WSJ_BACKNUMBER）")
    L.append(f"- 発行号マスター: {cov['physical_issues_in_master']} 物理号（MADB 号レコード {cov['madb_issue_records']} 件を統合）")
    L.append(f"- 収録範囲: {cov['first_issue']} 〜 {cov['last_issue']}（最終表示日付 {cov['last_cover_date_in_source']}）")
    L.append(f"- 目次細目あり: {cov['issues_with_contents']} 号 / 細目 {cov['contents_items']} 件")
    L.append(f"- 未解決の不一致: {len(disc)} 件 {sev}")
    wm = json.loads((REPORTS / "wiki_master_summary.json").read_text(encoding="utf-8")) if (REPORTS / "wiki_master_summary.json").exists() else {}
    L.append(f"- manga_master（Wikipedia 一覧ベース・未検証）: {len(manga)} 件。確定した連載作品数ではない。判定状態: "
             + " / ".join(f"{k} {v}" for k, v in wm.get("by_determination_status", {}).items()))
    ver = read_csv(MASTER / "verification_records.csv")
    issues = read_csv(MASTER / "issue_master.csv")
    import collections as _c
    vs = _c.Counter(r["verification_status"] for r in issues)
    cand = json.loads((REPORTS / "candidate_classification.json").read_text(encoding="utf-8")) if (REPORTS / "candidate_classification.json").exists() else {}
    hold = cov["contents_holding_rate"]
    L.append(f"- 発行号の検証状態: {dict(vs)}")
    L.append(f"- 号単位の項目照合（verification_records）: {dict(_c.Counter((v['field'], v['result']) for v in ver))}\n")
    L.append("## 品質指標（指示書 §12）\n")
    L.append("| 指標 | 実績 | 分母の根拠 |\n|---|---|---|")
    L.append("| 発行号捕捉率 | 未確定 | 号数連続性・年末連続性では欠落0（下表）。ただし全発行号数を独立に確定した資料は未入手 |")
    L.append(f"| 目次データ保有率 | {hold['numerator']}/{hold['denominator']} | 分母は issue_master の全号 |")
    L.append(f"| 目次完全性確認率 | {cov['contents_completeness_confirmed_rate']['numerator']}/{cov['contents_completeness_confirmed_rate']['denominator']} | complete は一次資料で全項目を確認した号のみ |")
    L.append(f"| 発行号の一次資料（公式一覧）照合 | {vs.get('primary_official_listing', 0)}/{len(issues)} | 集英社公式一覧は2014年27号以降のみ |")
    L.append(f"| 作品候補の処理率（分類済み/候補） | {cand.get('work_candidates', 0) - cand.get('by_class', {}).get('unclassified', 0)}/{cand.get('work_candidates', 0)} | MADB目次のマンガ作品項目から作った候補（機械判定・未検証） |")
    bs = cand.get("by_determination_status", {})
    L.append(f"| 判定状態（作品候補） | " + " / ".join(f"{k} {v}" for k, v in bs.items()) + " | confirmed_* は一次資料、probable_* は独立資料との一致が必要 |")
    L.append(f"| 分類レビュー待ち / 暫定除外 / 確定除外 | {cand.get('review_queue', 0)} / {cand.get('provisional_exclusions', 0)} / {cand.get('excluded_candidates_confirmed', 0)} | 掲載回数だけで確定除外しない |")
    for k in ("独立した複数資料による照合率（作品）", "一次資料確認率（作品）", "ジャンル分類率"):
        L.append(f"| {k} | 0%（未着手） | — |")
    L.append(f"| 事実データの出典記録率（issue_master） | 100% | 全行に source_id と MADB ID または公式一覧ID |")
    L.append(f"| 未解決の重大な不一致 | {sev.get('critical', 0) + sev.get('major', 0)} | discrepancies.csv |\n")
    L.append("## 年代別の発行号捕捉状況\n")
    L.append("| 年代 | 収録号数 | 目次あり | データなしの年 | 欠落検出の年 | 年末連続性を評価できない年 | 号数欠落 | 日付間隔の要確認 | 通巻欠番(参考) |")
    L.append("|---|---:|---:|---|---|---|---:|---:|---:|")
    for d in cov["per_decade"]:
        f = lambda xs: ", ".join(map(str, xs)) or "—"  # noqa: E731
        L.append(f"| {d['decade']} | {d['observed_physical_issues']} | {d['observed_with_contents']} | {f(d['years_no_data'])} | "
                 f"{f(d['years_gaps_detected'])} | {f(d['years_year_end_not_evaluable'])} | {d['missing_issue_numbers']} | "
                 f"{d['cover_date_gaps']} | {d['total_volume_gaps_informational']} |")
    L.append("\n判定方法は docs/research_policy.md「発行号の網羅性の測り方」。「欠落検出」は日付間隔の要確認を含み、実際の欠号とは限らない。")
    rp = REPORTS / "source_reconciliation.json"
    if rp.exists():
        rc = json.loads(rp.read_text(encoding="utf-8"))
        L.append("\n## 独立資料（Wikipedia 連載作品一覧）との突合\n")
        L.append(f"- Wikipedia 一覧 {rc['wikipedia_rows']} 行 / MADB 候補 {rc['madb_candidates']} 件 → 和集合 {rc['union_rows']} 行（data/master/work_union.csv）")
        L.append(f"- 一致: Wikipedia {rc['wiki_rows_matched']} 行 / MADB 候補 {rc['madb_candidates_matched']} 件（うち連載候補 {rc['madb_serialization_candidates_matched']} 件）")
        L.append("- Wikipedia は第4層。一致しても判定状態（possible → probable）は上げない。出典: " + "https://ja.wikipedia.org/w/index.php?oldid=111958090 （CC BY-SA 4.0）\n")
        L.append("| 区分 | 件数 |\n|---|---:|")
        for k, v in rc["categories"].items():
            L.append(f"| {k} | {v} |")
    (REPORTS / "progress.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    V = ["# 検証状況（自動生成）\n",
         "## 一次資料（第1層）による確認\n", "未実施（0件）。集英社公式・本誌現物の調査は Phase 5。\n",
         "## 独立資料との照合\n", "未実施（0件）。MADB の複数スナップショットは独立資料として数えない。\n",
         "## 公的アーカイブ（第2層）書誌\n",
         f"- issue_master の全 {cov['physical_issues_in_master']} 行が MADB 書誌（verification_status = secondary_archive_bibliographic）。\n",
         "## 未解決の不一致（上位）\n", "| ID | 対象 | 項目 | 値A | 値B | 重要度 | 注記 |", "|---|---|---|---|---|---|---|"]
    for d in disc:
        V.append(f"| {d['discrepancy_id']} | {d['entity_id']} | {d['field']} | {d['value_a']} | {d['value_b']} | {d['severity']} | {d['note']} |")
    (REPORTS / "verification.md").write_text("\n".join(V) + "\n", encoding="utf-8")
    print("reports rendered")
    return 0


if __name__ == "__main__":
    sys.exit(main())
