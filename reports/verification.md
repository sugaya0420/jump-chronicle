# 検証状況（自動生成）

## 一次資料（第1層）による確認

未実施（0件）。集英社公式・本誌現物の調査は Phase 5。

## 独立資料との照合

未実施（0件）。MADB の複数スナップショットは独立資料として数えない。

## 公的アーカイブ（第2層）書誌

- issue_master の全 2821 行が MADB 書誌（verification_status = secondary_archive_bibliographic）。

## 未解決の不一致（上位）

| ID | 対象 | 項目 | 値A | 値B | 重要度 | 注記 |
|---|---|---|---|---|---|---|
| D-00001 | JUMP-2012-36 | numberOfPages | 36 | 520 | minor | MADB has 2 records for this issue: M616435,M616436 |
| D-00002 | JUMP-2014-34 | release_date | 2014-07-21 | 2014-07-19 | major | MADB dateReleased と集英社公式の発売日が不一致（同種の発売日として比較）。集英社公式値を採用 |
| D-00003 | JUMP-2016-41 | release_date | 2016-09-26 | 2016-09-12 | review | MADB dateReleased が表示日付と同値（別種の日付の可能性）。発売日は集英社公式値を採用し、MADB値は madb_date_released に保持 |
| D-00004 | JUMP-2017-34 | release_date | 2017-08-07 | 2017-07-24 | review | MADB dateReleased が表示日付と同値（別種の日付の可能性）。発売日は集英社公式値を採用し、MADB値は madb_date_released に保持 |
| D-00005 | JUMP-1970-11 | total_volume_number | 52 | JUMP-2000-52 | major | 同一通巻番号が複数の号に付与されている |
| D-00006 | JUMP-1971-10 | total_volume_number | 106 | JUMP-1971-13 | major | 同一通巻番号が複数の号に付与されている |
| D-00007 | JUMP-1971-39 | total_volume_number | 133 | JUMP-1971-40 | major | 同一通巻番号が複数の号に付与されている |
| D-00008 | JUMP-1978-18 | total_volume_number | 485 | JUMP-1998-12 | major | 同一通巻番号が複数の号に付与されている |
| D-00009 | JUMP-2011-14 | total_volume_number | 2115 | JUMP-2011-16 | major | 同一通巻番号が複数の号に付与されている |
| D-00010 | JUMP-1971-11 | total_volume_number | 104 | JUMP-1971-10=106 | major | 号順に並べたとき通巻番号が増加していない |
| D-00011 | JUMP-1971-40 | total_volume_number | 133 | JUMP-1971-39=133 | major | 号順に並べたとき通巻番号が増加していない |
| D-00012 | JUMP-1998-12 | total_volume_number | 485 | JUMP-1998-11=1484 | major | 号順に並べたとき通巻番号が増加していない |
| D-00013 | JUMP-2000-52 | total_volume_number | 52 | JUMP-2000-51=1618 | major | 号順に並べたとき通巻番号が増加していない |
| D-00014 | JUMP-2011-15 | total_volume_number | 2114 | JUMP-2011-14=2115 | major | 号順に並べたとき通巻番号が増加していない |
| D-00015 | JUMP-1972-02 | cover_date | 9 | allowed<=7 after JUMP-1972-01 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00016 | JUMP-1989-08 | cover_date | 8 | allowed<=7 after JUMP-1989-07 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00017 | JUMP-1990-21 | cover_date | 14 | allowed<=7 after JUMP-1990-20 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00018 | JUMP-1992-21 | cover_date | 14 | allowed<=7 after JUMP-1992-20 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00019 | JUMP-1992-36 | cover_date | 14 | allowed<=7 after JUMP-1992-35 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00020 | JUMP-2000-07 | cover_date | 15 | allowed<=14 after JUMP-2000-05 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00021 | JUMP-2012-36 | cover_date | 14 | allowed<=7 after JUMP-2012-35 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00022 | JUMP-2012-45 | cover_date | 38 | allowed<=7 after JUMP-2012-44 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00023 | JUMP-2012-46 | cover_date | -24 | allowed<=7 after JUMP-2012-45 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00024 | JUMP-2013-22 | cover_date | 14 | allowed<=7 after JUMP-2013-21 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00025 | JUMP-2013-37 | cover_date | 14 | allowed<=7 after JUMP-2013-36 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00026 | JUMP-2017-08 | cover_date | 9 | allowed<=7 after JUMP-2017-07 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
| D-00027 | JUMP-2017-21 | cover_date | 13 | allowed<=7 after JUMP-2017-20 | review | 同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性 |
