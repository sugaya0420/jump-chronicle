# JUMP CHRONICLE ― 週刊少年ジャンプ歴代連載作品データベース

1968年の創刊（『少年ジャンプ』）から集計基準日 2026-12-05 までに週刊少年ジャンプ本誌で連載された全作品について、
網羅性・正確性・再現性を測定できるデータベースを構築するプロジェクトです。

**現状（Phase 4 途中・未検証）**: MADB 1.2.22 と集英社公式バックナンバー一覧から発行号マスター 2,821 号（1968年1号〜2026年53号）を生成。
`data/master/manga_master.csv` は MADB 目次からの機械判定による**連載候補**（674件、全件未検証）で、正式な連載作品数ではありません。
品質指標は `reports/coverage.json` と `reports/progress.md` を参照。

## データの出典
- メディア芸術データベース（MADB）データセット（https://github.com/mediaarts-db/dataset ）。
  本リポジトリのデータは MADB データセットを**加工して作成**したものです。MADB データセットは自由な二次利用が可能とされています。
  元データ（原本）は本リポジトリには含めていません。取得元・バージョン・SHA-256 は `data/reference/fetch_manifest.json`。
- 集英社「週刊少年ジャンプ」公式バックナンバー一覧（https://www.shonenjump.com/j/ 、2014年27号〜）。号数・合併表記・発売日の事実のみを派生利用し、元データ・画像は含めていません。
- Wikipedia日本語版「週刊少年ジャンプ連載作品の一覧」（https://ja.wikipedia.org/w/index.php?oldid=111958090 、CC BY-SA 4.0）。作品名・開始号・終了号を照合用に派生利用（data/master/work_union.csv）。原 wikitext は含めていません。
- MADB は公的アーカイブ（第2層）であり、本誌現物・集英社公式による一次資料確認は未実施です。

## 再現手順
```bash
pip install -r requirements.txt
git clone --depth 1 https://github.com/mediaarts-db/dataset ../mediaarts-db-dataset
python scripts/fetch/fetch_madb.py --git-repo ../mediaarts-db-dataset        # ver1.1 スナップショット
# 最新リリース: python scripts/fetch/fetch_madb.py --release-download  （または --release-dir ~/Downloads）
python scripts/run_pipeline.py --source-id MADB_DATASET_V1_1
python -m pytest -q
```

## ディレクトリ
`config/` 設定・情報源定義 / `data/raw` 原本（gitignore）/ `data/interim` 中間データ / `data/master` マスター /
`data/reference` 取得記録等 / `scripts/` 処理 / `tests/` 自動テスト / `docs/` 要件・方針・辞書 / `reports/` 品質レポート / `web/` 可視化（Phase 7）
