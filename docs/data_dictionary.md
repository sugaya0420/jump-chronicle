# データ辞書

## issue_master.csv（1行 = 1物理号）
| 列 | 内容 |
|---|---|
| issue_id | `JUMP-YYYY-NN`（号数上の年＋表示号数。合併号は先頭号数）|
| magazine_id / magazine_title | SJ=少年ジャンプ（MADB C119465）/ WSJ=週刊少年ジャンプ（C119459）|
| issue_year | 号数上の年（表示年。実発売年とは異なりうる）|
| issue_number | 表示号数 |
| combined_issue_number | 合併号の範囲 `N-M`（資料に相手号数がある場合のみ）|
| is_combined | MADB の合併フラグ |
| publication_date | 表紙表示日付（MADB yearDisplayed/monthDisplayed/dayDisplayed）|
| publication_date_combined_end | 合併号の表示日付の後端（MADB monthCombined/dayCombined）|
| release_date | 発売日。MADB `dateReleased` がある場合のみ。推定しない |
| date_precision | publication_date の精度 day/month/year/unknown |
| edition_type | print（電子版の区別は将来）|
| total_volume_number / volume_number | 通巻 / 巻 |
| page_count / price | ページ数 / 価格（原文）|
| contents_available / contents_item_count / manga_item_count | 目次細目の有無・件数・うちジャンル「マンガ作品」件数 |
| source_id | source_master.csv の ID |
| madb_issue_ids | 統合した MADB 号レコード ID（;区切り）|
| madb_date_published | MADB datePublished 原値（意味が版・レコードで揺れるため参考値）|
| verification_status | secondary_archive_bibliographic（第2層書誌）/ multi_source_confirmed / primary_confirmed / unverified |
| notes | 統合・未補完などの注記 |

## data/interim/madb_jump_contents__<sid>.csv（目次細目）
content_row_id（`<MADB号ID>#連番`）, madb_issue_id, issue_label, seq_in_issue, genre（MADB の細目ジャンル: マンガ作品/作品の情報/表紙 等）,
title, title_reading, headline（話数・サブタイトル）, creator, creator_reading, original_creator, contributor,
page_start, page_end, page_exclude, note, item_condition, source_id。

## discrepancies.csv
discrepancy_id, entity_type, entity_id, field, value_a, source_a, value_b, source_b,
severity（critical/major/minor/review）, status（open/resolved）, note。

## manga_master.csv ほか（Phase 4 以降）
指示書 §6 の必須列どおり。ヘッダのみ作成済み。
- verification_level: S/A/B/C/D/U（指示書 §7.2）。項目単位の検証（verification_records）から算出する。
- serialization_periods.period_type: regular_serialization / irregular_serialization / confirmed_hiatus /
  confirmed_non_publication / suspension / resumed_serialization / transfer / unknown。

## source_master.csv
source_id, name, layer(1-4), publisher, url, version, access_method, license, redistribution_of_raw,
derived_from, independent_research, status, note。

## issue_master 追加列（Gate 1 対応）
| 列 | 内容 |
|---|---|
| contents_status | complete（一次資料で全項目確認済みのみ）/ partial（目次細目が覆うページ < 総ページの80%）/ available_unverified / missing / conflicting（重複レコード間で細目が異なる、またはページ被覆 > 105%）|
| contents_page_coverage | 目次細目のページ範囲の和集合 / 総ページ数 |
| release_date_source | release_date を採った資料（MADB dateReleased または集英社公式一覧）|
| official_listing_id | 集英社公式バックナンバー一覧の id（例 2026-43）|
| confirmed_by | 号の存在を記録している資料（;区切り）|
| verification_status | primary_official_listing = 集英社公式一覧に掲載（号の存在・号数・合併表記・発売日のみ。表紙日付・目次は対象外）|

## manga_master 追加列（Phase 4・候補）
first_appearance_issue_id（初掲載号）/ first_serialization_issue_id（正式連載開始号の候補）/ last_serialization_issue_id（正式連載終了号の候補）/
last_appearance_issue_id（特別編等を含む最終掲載号）/ first_serialization_basis・last_serialization_basis（new_serial_marker / consecutive_run_start /
final_marker / consecutive_run_end / source_contents_end_reached）/ candidate_class / creators / source_id。
first_issue_id・last_issue_id は first/last_serialization_issue_id と同値。資料の目次収録末尾まで続く作品は終了号・終了日を空欄とする。

## publication_records.publication_type
regular_candidate（通常回の候補）/ one_shot（目次に読切表記）/ special（番外編・特別編・出張掲載・外伝・4コマ企画）。
