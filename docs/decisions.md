# 決定記録

## D-001 (2026-12-05) issue_id の形式
`JUMP-<号数上の年4桁>-<表示号数2桁>`。合併号は先頭号数。『少年ジャンプ』(SJ)期も同じ接頭辞で連番（1969年は1〜19号が SJ、20号以降が WSJ）。magazine_id で誌名を区別。

## D-002 MADB ID は末尾識別子で照合
2024-11-26 に MADB のリソース URI 名前空間が変更されたため。

## D-003 原本はコミットしない
MADB データセットは二次利用自由だが、サイズと出典管理の観点から raw は gitignore。取得スクリプト＋SHA-256 で再現。

## D-004 発行号の分母は未確定として扱う
通巻番号の欠番は増刊号消費の可能性があり欠号の証拠にしない。捕捉率の代わりに号数連続性・年末通巻連続性・日付間隔で欠落を検出する。

## D-005 一時的に旧版（ver1.1, 2022-02）で構築
実行環境から GitHub Releases の asset 本体を取得できないため。最新 1.2.22 の SHA-256 は config に記録済みで、取得でき次第差し替える。

## D-006 (Gate 1) 掲載号の4区分を分離
first_appearance / first_serialization / last_serialization / last_appearance を別列で管理。複数回掲載だけでは連載と判定しない（連続掲載ラン ≥4号 または 新連載表記＋後続掲載）。判定はすべて候補（verification_level U）。

## D-007 (Gate 1) 目次の存在と完全性を分離
contents_status を導入。2,371/2,821 は「目次データ保有率」であり完全性確認率ではない。目次未確認の号で掲載記録がない区間は serialization_periods で unknown とし、休載・非掲載と確定しない。

## D-008 集英社公式バックナンバー一覧で発行号を補完
2014年27号〜2026年53号（600件）。MADB 未収録の394号を追加し、重複206号は発売日・合併号を照合。release_date は MADB に無い場合のみ公式値で埋める（不一致は discrepancies に記録し上書きしない）。

## D-009 ジャジャン研は MADB 由来として扱う
サイト自己申告により掲載データは主に MADB を加工したもの。MADB との一致は独立確認に数えない。

## D-010 公開リポジトリでの中間データ
目次細目などの中間 CSV はコミットしない（スクリプトとハッシュで再現）。集英社サイト由来は号数・合併表記・発売日の事実のみを派生データとして保持し、原 JSON・画像は保存しない。

## D-011 作品の判定状態と候補ファイル構成（Gate 2, 2026-12-05）
- 判定状態: confirmed_serialization / probable_serialization / possible_serialization / confirmed_one_shot / confirmed_special / unresolved。
- 証拠の優先順位は 一次資料 → 独立した専門資料 → 掲載パターン。confirmed_* は一次資料、probable_* は独立資料との一致が必要。MADB 目次の掲載パターンだけでは possible_serialization 止まり。
- RUN_MIN=4・MAX_GAP=2・新連載表記は「候補抽出ルール」であり、正式連載の確定ルールではない。
- 掲載回数だけで確定除外しない。ファイルは all_candidates / serialization_candidates / classification_review_queue / provisional_exclusions / excluded_candidates（根拠による確定除外のみ）。
- 1〜3号掲載で読切表記のない作品、ラン長4〜6号の境界例、新連載表記はあるが連続ランのない作品はレビュー待ちに入れ、独立資料と突合する。

## D-012 日付項目の分離（Gate 2, 2026-12-05）
- cover_date（表紙表示日付、MADB yearDisplayed 等）/ publication_date（発行日。明示的な資料が無い間は null）/ release_date（発売日）/ timeline_date・timeline_date_basis・timeline_date_precision。
- 旧 publication_date 列は内容が表示日付だったため cover_date に改名した。
- 発売日: 集英社公式一覧がある号は公式値を採用。MADB dateReleased は madb_date_released に原値保持。MADB 値が表示日付と同値の場合は別種の日付（different_date_kind）として扱い、単純不一致にしない。
- timeline_date は発売日を原則とし、無い号のみ表示日付で代替（basis=cover_date_substitute）。作品の start_date/end_date は timeline_date。両端の basis が異なる場合は経過日数を算出しない。
- こち亀の最終回掲載号 2016年42号: 表示日付 2016-10-03、発売日 2016-09-17（集英社公式一覧）。旧テストの 2016-10-03 は表示日付だった。
