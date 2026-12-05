【Claude Codeより：JUMP CHRONICLE レビュー依頼（Gate 2）】

■ 対象フェーズ
Gate 1 条件付き承認の指示対応（優先1〜14）と Phase 4（作品候補の分類・掲載記録生成）の途中経過。Phase 3・4 とも完成ではありません。

■ 実施内容
- 最新 MADB（1.2.22, 2026-11-20 リリース）を取得し、公式 SHA-256 と全7ファイル一致を確認。ver1.1 との差分を生成
- 集英社「週刊少年ジャンプ」公式バックナンバー一覧（第1層、2014年27号〜2026年53号、600件）を取得し、発行号マスターに統合
- 目次の状態区分（complete / partial / available_unverified / missing / conflicting）を導入。保有率と完全性確認率を分離
- 年代別・号別の発行号欠落リストと目次欠損リストを作成
- 独立資料の調査：ジャジャン研は MADB を主な出典とするため独立資料として数えない（source_dependencies に登録）。ゼブラックは利用規約上の複製禁止のため使用しない
- 作品候補 2,297件を 連載候補 / 読み切り候補 / 特別編・企画 / 未分類 に機械分類。publication_records・manga_master・serialization_periods を生成
- first_appearance / first_serialization / last_serialization / last_appearance と publication_type を分離
- 重点作品テストを追加（こち亀、男一匹ガキ大将、ONE PIECE、HUNTER×HUNTER、ブラッククローバー、ルリドラゴン）

■ 成果物
- data/master/issue_master.csv（2,821号）, verification_records.csv, discrepancies.csv
- data/master/manga_master.csv（連載候補 674件・全件未検証）, publication_records.csv（41,891件）, serialization_periods.csv（848件）, excluded_candidates.csv（1,623件）
- reports/coverage.json, progress.md, verification.md, issue_gaps.csv（69件）, contents_gaps.csv（455件）, madb_version_diff.md, candidate_classification.json, key_works_preview.md
- data/reference/fetch_manifest.json（MADB）, fetch_manifest_shueisha.json（集英社公式）
- docs/decisions.md に D-006〜D-010（Gate 1 の決定）を追記

■ GitHub Issue・PR・コミット
- ブランチ: phase1-3/madb-issue-master（最新コミット 987d815、main 7246dfb からの変更 72ファイル超）
- PR: {{PR_URL}}
- Issue: {{ISSUES}}
- CI（validate.yml）: {{CI_RESULT}}

■ 使用した情報源と取得状況
- MADB データセット ver1.1（公式リポジトリ, 2022-02-12）: 取得済み
- MADB データセット 1.2.22（Releases, 2026-11-20）: 取得済み・SHA-256 一致
- 集英社公式バックナンバー一覧 JSON: 取得済み（sha256 66dac9fd…, robots.txt の Crawl-delay 2 を遵守、原データはコミットしない）
- 国立国会図書館サーチ、マンガペディア等: 未取得（実行環境からの接続不可）
- 本誌現物: 未確認

■ 取得したデータ件数
- MADB 1.2.22: 号レコード 2,429件（ver1.1 比で 2022年42〜52号の 11件が追加）、目次細目 74,854件（変更は表題修正 8件のみ）
- MADB の目次細目は 2017年33号まで、号レコードは 2018年28号まで（＋2022年42〜52号）
- 発行号マスター: 2,821号（MADB 2,427号＋公式一覧のみ 394号、重複 206号）
- 年代別の号数: 1960年代 39 / 1970年代 503 / 1980年代 501 / 1990年代 482 / 2000年代 482 / 2010年代 480 / 2020年代 334

■ 独立資料との照合件数
- MADB と集英社公式一覧の重複 206号: 発売日 一致 203 / 不一致 3（2014年34号、2016年41号、2017年34号）、合併号表記 一致 16
- 作品単位の独立資料照合: 0件

■ 一次資料で確認できた件数
- 号の存在と発売日（集英社公式一覧、primary_official_listing）: 600号。ただし公式一覧は目次を含まないため、目次・作品の一次資料確認は 0件
- 本誌現物確認: 0件

■ 品質指標の実績
- 号番号の欠落: 全年で 0件（1968年〜2026年）。年末の通巻連続性・発売日間隔で評価不能なのは 1968年・2000年
- 号内の発行間隔の要確認年: 1972, 1989, 1990, 1992, 2000, 2012, 2013, 2017
- 目次データ保有率: 2,371 / 2,821 号（保有率であり完全性ではない）
- 目次完全性確認率: 0 / 2,821（complete は一次資料で全項目確認した号のみ）
- 目次状態: available_unverified 2,366 / missing 450 / conflicting 3 / partial 2
- 全発行号数（分母）は未確定のため、号の捕捉率は算出していない
- 作品候補 2,297件: 連載候補 674 / 読み切り候補 1,498 / 特別編・企画 7 / 未分類 118（全件 verification_level U。連載候補の件数は正式連載作品数ではない）

■ 不一致・未確認事項
- 未解決の不一致 27件（major 13 / review 13 / minor 1）
- 通巻の欠番 56件: 未解決のまま保持（増刊号仮説は採用していない）。1998年12号は根拠がないため修正していない
- 2017年34号以降の目次がないため、それ以降の作品・連載状況は判定できない（ONE PIECE・HUNTER×HUNTER 等の「最終」は目次データの終端であり終了ではない）
- 連載判定ルール（4号以上の連続掲載、または「新連載」表記＋2号以上）は暫定であり、正式連載の定義として承認を得ていない

■ テスト結果
- validate_master.py: エラー 0件
- pytest: 22件すべて成功
  - こち亀: 初掲載 1976年29号（読み切り）、連載開始 1976年42号、連載終了 2016年42号（2016-10-03）
  - 男一匹ガキ大将: 1983年5号は最終掲載だが連載最終回ではない（one_shot）
  - ONE PIECE / HUNTER×HUNTER / ブラッククローバー: end_date は null
  - HUNTER×HUNTER の非掲載区間は unknown（休載確定にしない）
  - ルリドラゴン: 目次データ範囲外のため作品マスターに含まれない（不在として扱う）

■ 判断が必要な事項
1. 連載判定の暫定ルール（RUN_MIN=4、MAX_GAP=2、新連載表記）を Phase 4 の基準として進めてよいか
2. 2017年34号以降の目次ソースの選定（集英社公式の各号ページ、NDL、現物確認のいずれを優先するか）
3. リポジトリは現在 public です。MADB 由来の加工データ（約12MB）はMADBの二次利用条件の範囲内と判断してコミットしていますが、公開設定はオーナーの判断事項です
4. 発売日不一致 3件の扱い（現状は MADB 値を保持し、公式値との差を discrepancies に記録）

■ Claude Codeからの提案
- 2017年34号以降の目次は、集英社公式の各号ページ（目次掲載がある範囲）を第1層として優先し、取得前に利用規約と robots.txt を確認する
- 重点作品から順に、単行本の巻末初出一覧など独立資料での照合を始める
- 連載候補 674件のうち境界例（4〜6号のみの連続掲載）をレビュー対象として抽出する

■ 次の作業予定
- PR の CI 結果確認と ChatGPT による GitHub 上での直接監査の依頼
- 2017年34号以降の目次ソース調査
- 連載判定の境界例リストの作成と、重点作品の独立資料照合
