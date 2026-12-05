# CLAUDE.md — JUMP CHRONICLE 作業ルール

週刊少年ジャンプ本誌（1968年創刊号〜集計基準日 2026-12-05）の歴代連載作品DB。詳細は docs/requirements.md。

## 体制
- オーナー: ユーザー / PM・レビュー: ChatGPT / 実行: Claude Code
- 通常の技術判断は自律で進める。以下は ChatGPT 向けレビュー依頼文（docs/review_policy.md のテンプレート）を作る:
  対象・連載定義の変更、解消できない資料間矛盾、権利問題、DB構造の大幅変更、品質基準未達、外部公開。

## 絶対ルール
1. 推測・架空の値で欠損を埋めない。分からないものは null / unknown。
2. 単一の作品一覧のみに依存した調査を禁止する。作品一覧起点（Wikipedia 等）と雑誌掲載記録起点（発行号 → 目次 → 作品）の両方の調査を実施し、候補の和集合と差分を管理する。一覧に無い作品を調査対象から除外しない（Gate 2 再レビューで改訂、2026-12-05）。
3. 第3・4層資料だけの情報を一次資料確認済みにしない。公的アーカイブ書誌と現物確認も区別する。
4. 同一元データ由来の資料を独立資料として数えない（data/master/source_dependencies.csv）。
5. 号数上の年 / 表示日付 / 発売日 を分離。release_date は資料の発売日フィールドからのみ。
6. 資料不足の非掲載は unknown。休載（confirmed_hiatus）にしない。
7. 連載中作品の end_date は null。集計基準日で上書きしない。
8. 生成済みCSVを手で直さない。手動修正は修正データ（理由・根拠・日時・修正者付き）として別管理。
9. 判断困難な作品は除外せず候補として保持（excluded_candidates.csv / review）。
10. 分母が確定しない指標を確定値として報告しない。品質基準未達で「完成」「完全検証済み」と言わない。
11. リポジトリの公開設定変更・GitHub Pages等の外部公開は承認なしに行わない。認証情報をコミットしない。
12. 原本（data/raw）はコミットしない。取得スクリプト・出典・SHA-256のみ管理（data/reference/fetch_manifest.json）。

## 作業手順
- ブランチを切って作業 → PR（変更内容・検証結果・残課題）→ CI（validate.yml）緑で main へ。
- パイプライン: `python scripts/fetch/fetch_madb.py ...` → `python scripts/run_pipeline.py --source-id <SID> [--strict] [--public-only]` → `pytest`
- ゼブラック・Wikipedia の原本はコミットしない。ゼブラック由来の掲載記録も data/interim のみ。外部公開は利用条件の整理が終わるまで行わない（docs/data_sources_and_licenses.md）。
- MADB の ID は URI ではなく末尾識別子（C119459 等）で照合（2024-11 に名前空間変更あり）。
- 少年ジャンプ: MADB C119465（1968-08-01〜1969-10-13 月2回刊）/ 週刊少年ジャンプ: C119459（1969年20号〜）。
