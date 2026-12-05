# データの出典・利用条件・ライセンス整理（2026-12-05 時点、未確定事項を含む）

外部公開（GitHub Pages 等・リポジトリの公開範囲変更）は、この表の「要確認」がすべて解消し、オーナーと ChatGPT の承認を得るまで行わない。
オーナーによる取得許可は、権利者による利用許諾ではない。

| source_id | 提供者 | 版の識別 | 利用条件（確認した範囲） | 帰属表示 | リポジトリに入るもの | 入れないもの | 公開可否 |
|---|---|---|---|---|---|---|---|
| MADB_DATASET_1_2_22 | 文化庁 メディア芸術データベース | Release 1.2.22（2026-11-20）、SHA-256 は fetch_manifest.json | README で自由な二次利用可（加工の明記等の配慮事項あり。法的契約ではない） | README に「MADB データセットを加工して作成」と明記 | 号・目次から派生した表（issue_master, publication_records 等） | 原本 JSON | 配慮事項を満たせば可の見込み。正式確認は要 |
| SHUEISHA_WSJ_BACKNUMBER | 集英社（shonenjump.com） | 2026-12-05 取得 JSON の SHA-256 | 利用条件の明示なし。サイト表記「無断複製転載禁止」あり | 出典 URL | 号数・合併表記・発売日（事実）| 原 JSON・画像 | 要確認 |
| WIKIPEDIA_WSJ_LIST | Wikipedia 日本語版 | revid 111958090 | CC BY-SA 4.0 | permalink・ライセンス名・加工の旨 | 作品名・作者名・開始号・終了号・備考を照合用に派生した表（work_union, manga_master の wiki_* 列） | 原 wikitext | 派生表に CC BY-SA の継承が及ぶかを要確認（事実の抽出か、表の翻案か） |
| ZEBRACK_INDEX | 集英社（ゼブラック） | 取得日時と各レスポンスの SHA-256（Mac の manifest.csv） | 規約は「個人的に利用する以外の目的」での複製等を禁止。オーナーが照合用の取得を許可（2026-12-05） | — | 照合結果のみ（manga_master の *_appearance 列、field_verifications、serialization_periods の unknown 区間） | 原本、ゼブラック由来の掲載記録（data/interim のみ） | 照合結果の公開可否も要確認。疑義が残る場合は公開しない |

## コードとデータのライセンス
- コード（scripts/, tests/）とデータ（data/, reports/）のライセンスは分けて定める。現時点ではどちらも未設定（LICENSE ファイルなし）。設定はオーナー判断。
- データには上記の各出典の条件が個別に及ぶ。単一のライセンスを付けられない可能性がある。

## 利用条件に疑義がある場合
追加取得と公開を停止し、許可された代替資料（MADB、NDL 等）を使う。
