# 進捗・品質レポート（自動生成: scripts/export/render_reports.py）

- 集計基準日: 2026-12-05
- 使用データ: `MADB_DATASET_1_2_22` ＋ 集英社公式バックナンバー一覧（SHUEISHA_WSJ_BACKNUMBER）
- 発行号マスター: 2821 物理号（MADB 号レコード 2429 件を統合）
- 収録範囲: JUMP-1968-01 〜 JUMP-2026-53（最終表示日付 2022-12-12）
- 目次細目あり: 2371 号 / 細目 74854 件
- 未解決の不一致: 27 件 {'minor': 1, 'major': 10, 'review': 13}
- manga_master（Wikipedia 一覧ベース・未検証）: 797 件。確定した連載作品数ではない。判定状態: possible_serialization 140 / probable_serialization 633 / unresolved 24
- 発行号の検証状態: {'secondary_archive_bibliographic': 2221, 'primary_official_listing': 600}
- 号単位の項目照合（verification_records）: {('existence', 'match'): 206, ('release_date', 'match'): 203, ('release_date', 'mismatch'): 1, ('combined_issue_number', 'match'): 16, ('release_date', 'different_date_kind'): 2, ('existence', 'source_only'): 394}

## 品質指標（指示書 §12）

| 指標 | 実績 | 分母の根拠 |
|---|---|---|
| 発行号捕捉率 | 未確定 | 号数連続性・年末連続性では欠落0（下表）。ただし全発行号数を独立に確定した資料は未入手 |
| 目次データ保有率 | 2371/2821 | 分母は issue_master の全号 |
| 目次完全性確認率 | 0/2821 | complete は一次資料で全項目を確認した号のみ |
| 発行号の一次資料（公式一覧）照合 | 600/2821 | 集英社公式一覧は2014年27号以降のみ |
| 作品候補の処理率（分類済み/候補） | 2179/2297 | MADB目次のマンガ作品項目から作った候補（機械判定・未検証） |
| 判定状態（作品候補） | possible_serialization 674 / unresolved 1623 | confirmed_* は一次資料、probable_* は独立資料との一致が必要 |
| 分類レビュー待ち / 暫定除外 / 確定除外 | 1578 / 1505 / 0 | 掲載回数だけで確定除外しない |
| 独立した複数資料による照合率（作品） | 0%（未着手） | — |
| 一次資料確認率（作品） | 0%（未着手） | — |
| ジャンル分類率 | 0%（未着手） | — |
| 事実データの出典記録率（issue_master） | 100% | 全行に source_id と MADB ID または公式一覧ID |
| 未解決の重大な不一致 | 10 | discrepancies.csv |

## 年代別の発行号捕捉状況

| 年代 | 収録号数 | 目次あり | データなしの年 | 欠落検出の年 | 年末連続性を評価できない年 | 号数欠落 | 日付間隔の要確認 | 通巻欠番(参考) |
|---|---:|---:|---|---|---|---:|---:|---:|
| 1960s | 39 | 39 | — | — | 1968 | 0 | 0 | 4 |
| 1970s | 503 | 502 | — | 1972 | — | 0 | 1 | 34 |
| 1980s | 501 | 501 | — | 1989 | — | 0 | 1 | 12 |
| 1990s | 482 | 481 | — | 1990, 1992 | — | 0 | 3 | 1 |
| 2000s | 482 | 482 | — | 2000 | 2000 | 0 | 1 | 0 |
| 2010s | 480 | 366 | — | 2012, 2013, 2017 | — | 0 | 7 | 2 |
| 2020s | 334 | 0 | — | — | — | 0 | 0 | 0 |

判定方法は docs/research_policy.md「発行号の網羅性の測り方」。「欠落検出」は日付間隔の要確認を含み、実際の欠号とは限らない。

## 独立資料（Wikipedia 連載作品一覧）との突合

- Wikipedia 一覧 797 行 / MADB 候補 2297 件 → 和集合 2430 行（data/master/work_union.csv）
- 一致: Wikipedia 672 行 / MADB 候補 677 件（うち連載候補 643 件）
- Wikipedia は第4層。一致しても判定状態（possible → probable）は上げない。出典: https://ja.wikipedia.org/w/index.php?oldid=111958090 （CC BY-SA 4.0）

| 区分 | 件数 |
|---|---:|
| creator_mismatch | 18 |
| duplicate_or_series_merge_candidate | 19 |
| end_issue_mismatch | 44 |
| madb_only_other_candidate | 1589 |
| madb_only_serialization_candidate | 31 |
| matches_provisional_exclusion | 35 |
| same_title_different_work_candidate | 2 |
| start_issue_mismatch | 28 |
| title_mismatch | 70 |
| wiki_only_in_madb_contents_range | 4 |
| wiki_only_outside_madb_contents_range | 121 |
