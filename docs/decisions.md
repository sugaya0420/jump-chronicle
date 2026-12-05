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

## D-013 Wikipedia 連載作品一覧との突合（Gate 2, 2026-12-05）
- 「週刊少年ジャンプ連載作品の一覧」revid 111958090 を独立資料（第4層）として取得。参考文献は本誌各号と西村繁男『まんが編集術』巻末リスト（〜1998年）で、MADB 由来の記載はない。
- 照合方法: ①正規化タイトル完全一致（同名でも作者不一致かつ開始が52号超離れる場合は別作品候補）②前方一致・類似度0.88以上＋作者一致 ③作者一致＋掲載期間の重なり50%以上（カタカナ/英字表記差に対応）。
- 一般百科事典であり専門資料ではないため、一致しても determination_status は上げない（possible のまま）。probable への昇格に使う専門資料は別途選定が必要（レビュー事項）。
- Wikipedia は改題作品を別作品、単行本巻数が継続する第2部を同一作品として扱う独自の単位を持つ。単位の違いは duplicate_or_series_merge_candidate として記録する。
- 2017年34号以降の作品は Wikipedia 側にのみ存在（wiki_only_outside_madb_contents_range）。目次欠損を連載終了・休載の根拠にしない。
- ゼブラック・少年ジャンプ＋は利用規約が個人利用以外の複製を禁止しているため、オーナー判断（2026-12-05）により使用しない。

## D-014 作品マスターを Wikipedia 一覧ベースに変更し、目次で照合する（オーナー指示 2026-12-05）
- オーナー指示「ウィキをもとに作成して、ゼブラックで確認するようにして」により、manga_master の作品リストを Wikipedia「週刊少年ジャンプ連載作品の一覧」とする。CLAUDE.md 絶対ルール2（作品名一覧起点の調査禁止）と対立するため ChatGPT レビュー対象。号→目次→作品の逆引き（MADB 掲載パターン候補 all_candidates / madb_pattern_serialization.csv）は並行して維持し、両者の差分を source_reconciliation で管理する。
- 判定: Wikipedia 掲載＋開始号と終了号（連載中は目次がある最新号）に目次上の掲載あり → probable_serialization。目次があるのに掲載が見つからない → unresolved。目次データが無い → possible_serialization。confirmed_* は付けない。
- first/last_appearance は目次で観測した掲載と Wikipedia の開始・終了号のうち最も早い/遅い号。同名別作品の混入を防ぐため、開始〜終了±104号の範囲外の掲載は作者一致の場合のみ採用。
- 連載期間内で目次があるのに掲載が無い3号超の区間は period_type=unknown（休載確定にしない）。
- 電子版限定作品（7行）は scope_status=needs_review_digital_only、判定 unresolved。
- ゼブラック目次（集英社の電子版、2014年27号〜）はオーナーの明示許可を得て照合にのみ使う。生データは Mac / data/raw のみ、コミットしない。電子版の収録内容であり紙版と異なる可能性がある。

## D-015 Gate 2 再レビュー対応（2026-12-05）
- CLAUDE.md 絶対ルール2を改訂（単一の作品一覧への依存を禁止し、一覧起点と目次起点の和集合・差分を管理）。
- 作品マスターを統合候補マスター化: Wikipedia 797作品＋Wikipedia に対応しない MADB 連載候補（判定表 reports/madb_only_serialization_judgments.csv、手動判定は data/corrections/work_judgments.csv）。手動判定は Claude の暫定判定で、確認待ち。
- 候補照合（検索）と作品ID確定（採否）を分離（data/master/work_candidate_links.csv）。採否ルール: 同名は連載期間内の掲載があれば採用（作者表記の不一致はフラグ）。前方一致は、他行と同名一致済みの候補（続編・外伝・別部）には使わない。作者＋期間は、同名・前方一致の採用がない作品に限り、候補の掲載の8割以上が期間内かつ期間内の目次の過半に掲載がある場合のみ。
- probable_serialization は「開始号・終了号に掲載がある」ことの判定であり、正式な連載開始・終了の確認ではない。項目単位の検証は field_verifications.csv（appearance_in_contents と official_serialization_start/end を分離）。verification_level（作品単位）とは別。
- 不定期・隔週の連載中作品の直近52号以内の掲載は、連載継続の確定根拠にしない（field_verifications の result=absent_latest_recent_irregular、review_flags=ongoing_not_confirmed_irregular）。
- 掲載区間は非重複の区間に分割（serialization / unknown 掲載記録なし / unknown 目次データなし）。目次欠損号は区間を分割し、非掲載に数えない。末尾の非掲載も処理する（scripts/lib/periods.py）。
- edition_scope: print / print_then_digital / digital_only / digital_after_print。電子版限定作品も対象に含める。
- 厳格ビルド（--strict）は入力不足をエラーにする。--public-only はゼブラックを除く公開資料だけで再計算し、master を上書きせず reports/public_only_build_summary.json に出す。
- 掲載実績件数は MADB 由来（保存）とゼブラック由来（ローカルのみ）と作品×号の重複除去を分けて報告する。
