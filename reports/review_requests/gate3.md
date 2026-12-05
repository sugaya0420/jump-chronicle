【Claude Codeより：JUMP CHRONICLE レビュー依頼（Gate 2 指示対応の報告）】

■ 対象フェーズ
Gate 2 条件付き承認の指示対応（P0〜P1）と、オーナー指示による作品マスター方針変更（D-014）。Phase 3・作品マスターとも完成ではありません。

■ 実施内容
- P0 GitHub: Issue 16件登録、作業ブランチ push、PR 作成、CI 実行（URL は下記）
- P0 独立資料: Wikipedia「週刊少年ジャンプ連載作品の一覧」（revid 111958090、2026年53号まで反映）を取得し、MADB 候補 2,297件と突合。和集合と差分一覧を生成
- P0 2017年34号以降: 集英社公式サイトには号ごとの目次ページが無いことを確認。少年ジャンプ＋の号ページは宣伝文のみ。ゼブラック（集英社の電子書店）の目次 API で 600号（2014年27号〜2026年53号）を取得（オーナーの明示許可、3秒間隔、ログイン・規約同意操作なし、画像なし）
- オーナー指示（D-014）: manga_master を Wikipedia 一覧ベースに作り直し、開始号・終了号の掲載を目次（MADB・ゼブラック）で照合
- 判定状態6種の導入、候補ファイルを5種に分割（確定除外は根拠があるもののみ）
- 日付の分離（cover_date / publication_date / release_date / timeline_date＋basis＋precision）。発売日不一致3件の再判定

■ 成果物
- data/master/manga_master.csv（Wikipedia ベース 797作品）, publication_records.csv（MADB 由来 42,968件）, serialization_periods.csv（1,016件）
- data/master/all_candidates.csv, serialization_candidates.csv, classification_review_queue.csv, provisional_exclusions.csv, excluded_candidates.csv, madb_pattern_serialization.csv, work_union.csv
- reports/source_reconciliation.csv/.json, wiki_master_summary.json, candidate_classification.json, progress.md
- docs/decisions.md D-011〜D-014、research_policy.md（ゼブラック利用条件）、data_dictionary.md

■ GitHub Issue・PR・コミット
- PR: https://github.com/sugaya0420/jump-chronicle/pull/17
- コミット: 2559f8d595cd489461c72b782a1240c222952e08（main 7246dfb からの変更 87ファイル）
- CI: https://github.com/sugaya0420/jump-chronicle/actions/runs/47565250970 （pull_request）, https://github.com/sugaya0420/jump-chronicle/actions/runs/47565238138 （push） / success（2回とも head 2559f8d）
- Issue: #1〜#16 https://github.com/sugaya0420/jump-chronicle/issues

■ 使用した情報源と取得状況
- MADB 1.2.22（第2層）: 取得済み・SHA-256 一致
- 集英社公式バックナンバー一覧（第1層、号・発売日）: 600件
- Wikipedia 連載作品一覧（第4層、CC BY-SA 4.0）: 797行。参考文献は本誌各号と西村繁男『まんが編集術』巻末リスト（〜1998年）。MADB 由来の記載なし。原 wikitext はコミットしない
- ゼブラック目次 API（集英社の電子版、第1層相当だが電子版の収録内容）: 600号すべて HTTP 200、計 2.7MB。生データ・ゼブラック由来の掲載記録はコミットしない（照合結果のみ）
- 少年ジャンプ＋: 完全な目次なし。使用しない

■ 取得したデータ件数
- 発行号マスター 2,821号（変更なし）
- 目次: MADB 2,371号＋ゼブラック 600号。ゼブラックにより目次が missing だった 450号のうち 448号を補完（残り 1979年2号・1991年21号）。ゼブラック目次行 13,963行
- Wikipedia 一覧: 紙版 790行・電子版限定 7行
- 2017年34号以降に開始した作品（Wikipedia）: 125作品

■ 独立資料との照合件数
- Wikipedia × MADB 候補: Wikipedia 797行中 672行、MADB 候補 2,297件中 677件が一致
- 差分: タイトル不一致 70 / 作者不一致 18 / 開始号不一致 28 / 終了号不一致 44 / 暫定除外との一致 35 / 重複・シリーズ統合候補 19 / 同名別作品候補 2 / Wikipedia のみ（MADB 目次範囲内）4 / Wikipedia のみ（範囲外）121 / MADB のみの連載候補 31 / MADB のみのその他候補 1,589
- Wikipedia ベースの作品の開始号・終了号照合: 両方で掲載確認 777（不定期・隔週の連載中 2作品は直近52号以内の掲載で判定。電子版限定 6作品は対象範囲の判断待ちのため unresolved）、片方または両方で不在 17、目次なし・終了号の記載なし 3

■ 一次資料で確認できた件数
- 号の存在・発売日（集英社公式一覧）: 600号
- ゼブラック目次での開始・終了号の掲載確認は「電子版」の確認であり、紙版の一次資料確認ではないため confirmed_* は付けていない
- 本誌現物確認: 0件

■ 品質指標の実績
- 作品判定（manga_master 797）: probable_serialization 771 / unresolved 24 / possible_serialization 2。confirmed 0。全件 verification_level U
- MADB 候補 2,297: possible_serialization 674 / unresolved 1,623。レビュー待ち 1,578（1〜3号掲載で読切表記なし 1,424、境界例 36、未分類 118）、暫定除外 1,505、確定除外 0
- 目次データ保有率: MADB とゼブラックを合わせて 2,819/2,821号（保有率であり完全性ではない）。完全性確認率 0
- 発売日: 公式一致 203 / 公式のみ 394 / MADB のみ（未照合）223 / 同種比較で公式採用 1 / 別種の日付 2 / 発売日なし 1,998（timeline は表示日付で代替し basis を明示）
- 未解決の不一致（open）: major 10 / review 13 / minor 1

■ 不一致・未確認事項
- 発売日不一致 3件の再判定: 2014年34号は同種の発売日として公式値（7/19）を採用。2016年41号・2017年34号は MADB dateReleased が表示日付と同値で、別種の日付として別項目（madb_date_released）に保持
- こち亀の終了日: 最終回 2016年42号の発売日は 2016-09-17（公式一覧）、表示日付は 2016-10-03。前回報告の 2016-10-03 は表示日付だった。end_date は発売日に修正
- ブラッククローバー: Wikipedia では 2023年38号で本誌終了（移籍）。前回テストの「終了号なし」は MADB 目次の終端によるもので誤り。修正済み
- unresolved 24件の主因は表記ゆれ（例: コブラ / SPACE ADVENTURE コブラ）。個別確認が必要
- ゼブラック目次は電子版。紙版との差（電子版のみの企画、カラー版表記）がある

■ テスト結果
- validate_master.py: エラー 0件
- pytest: 26件すべて成功（こち亀の初掲載・連載開始・終了号と発売日、ガキ大将 1983年5号、ONE PIECE・HUNTER×HUNTER の end_date null、HUNTER×HUNTER の非掲載区間は unknown、ブラッククローバーの終了号、ルリドラゴン、発売日不一致の扱い、候補ファイルの保持、confirmed を付けないこと）
- CI: success（2回とも head 2559f8d）

■ 判断が必要な事項
1. D-014（Wikipedia 一覧を作品リストの起点にする）は、オーナー指示によるものだが CLAUDE.md 絶対ルール2「作品名一覧起点の調査は禁止」と対立する。号→目次→作品の逆引き（MADB 候補）は並行維持し差分を管理しているが、ルール2の改訂または例外規定が必要
2. Wikipedia（一般百科事典）＋目次（MADB・ゼブラック電子版）での開始・終了号の掲載確認を probable_serialization とする基準でよいか
3. ゼブラックの利用: 規約は「個人利用以外の複製」を禁止している。生データと掲載記録はコミットせず、照合結果のみを public リポジトリに入れている。この扱いでよいか（リポジトリは現在 public のまま）
4. 電子版限定作品（7件）を対象に含めるか

■ Claude Codeからの提案
- unresolved 24件と、MADB のみの連載候補 31件を優先して個別確認する
- 紙版の一次資料確認は、重点作品から国立国会図書館の現物または単行本巻末の初出一覧で進める
- リポジトリを private にすれば、ゼブラック・Wikipedia 由来の扱いの懸念が小さくなる（オーナー判断）

■ 次の作業予定
- PR の CI 結果確認と ChatGPT による GitHub 上の直接監査
- unresolved 24件・MADB のみ連載候補 31件の個別確認
- 1〜3号掲載作品 1,424件のうち Wikipedia に無いものの読切判定の補強
