# アーキテクチャ

```
fetch (scripts/fetch/fetch_madb.py)
  └─ data/raw/madb/<source_id>/*.zip   ← 原本（gitignore）、SHA-256 を data/reference/fetch_manifest.json に記録
extract (scripts/normalize/extract_madb_jump.py)
  └─ data/interim/madb_jump_issues__<sid>.jsonl   号レコード＋目次ブランクノード解決済み（gitignore）
  └─ data/interim/madb_jump_contents__<sid>.csv   目次細目 1行1項目
  └─ data/reference/madb_jump_magazines__<sid>.json
build (scripts/normalize/build_issue_master.py)
  └─ data/master/issue_master.{csv,json}, reports/coverage.json, reports/discrepancies.csv
reference (scripts/normalize/build_reference_tables.py)
  └─ source_master / source_dependencies / genre_master / 後続フェーズ用の空テーブル
validate (scripts/validate/validate_master.py, tests/)
```
- 入力（raw）・設定（config）・コード（git commit）が同じなら出力はバイト一致（tests/test_reproducibility.py）。
- 手動修正は今後 `data/reference/corrections/*.csv`（修正理由・根拠・修正者・日時）として入力側に置き、生成物は直接編集しない。
- MADB の版差（ver1.1 は cm102 に目次がブランクノードで同梱。1.2.x はファイル構成が変わった可能性）に対応するため、
  抽出は @type と isPartOf の末尾ID で汎用的に行い、号を指す別レコードも拾う（pass 2）。
