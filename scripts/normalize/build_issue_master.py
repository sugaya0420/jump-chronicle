"""Build data/master/issue_master.{csv,json} + coverage reports from extracted MADB issue records.

Rules (see docs/research_policy.md):
  * One row = one physical issue. Key = (displayed year, first displayed issue number).
  * 号数上の年 (issue_year) / 表示日付 (cover_date) / 発売日 (release_date) are kept separate.
    release_date is filled ONLY from MADB `dateReleased`; it is never derived.
  * Combined issues: combined_issue_number only when MADB gives the partner number; otherwise
    is_combined=true and the partner is left blank (never guessed).
  * Several MADB records for the same physical issue are merged; conflicting values go to
    reports/discrepancies.csv and the row keeps all MADB ids.
  * Expected issue counts are reported ONLY where derivable from MADB 通巻 (totalVolumeNumber)
    of the first issue of consecutive years; otherwise null.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import INTERIM, MASTER, REPORTS, load_yaml, madb_local_id, plain_value, read_csv, write_csv, write_json  # noqa: E402

ISSUE_FIELDS = [
    "issue_id", "magazine_id", "magazine_title", "issue_year", "issue_number", "combined_issue_number",
    "is_combined", "cover_date", "cover_date_combined_end", "release_date", "date_precision",
    "edition_type", "total_volume_number", "volume_number", "page_count", "price", "contents_available",
    "contents_item_count", "manga_item_count", "contents_status", "contents_page_coverage", "source_id", "madb_issue_ids", "madb_date_published",
    "release_date_source", "official_listing_id", "confirmed_by",
    "verification_status", "notes",
    "publication_date", "madb_date_released", "release_date_status", "timeline_date", "timeline_date_basis", "timeline_date_precision",
]
# 目次細目が覆うページ数 / 総ページ数 がこれ未満なら partial（経験的閾値。docs/research_policy.md）
PARTIAL_THRESHOLD = 0.8
DISC_FIELDS = ["discrepancy_id", "entity_type", "entity_id", "field", "value_a", "source_a", "value_b", "source_b",
               "severity", "status", "note"]


def to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def issue_no(v):
    """'42' / 'No.42' -> 42 (1.2.x では 'No.42' 表記がある)。それ以外の形は None（推測しない）。"""
    m = re.fullmatch(r"\s*(?:No\.\s*)?(\d+)\s*", str(v)) if v is not None else None
    return int(m.group(1)) if m else None


def ymd(y, m, d):
    y, m, d = to_int(y), to_int(m), to_int(d)
    if y and m and d:
        return f"{y:04d}-{m:02d}-{d:02d}", "day"
    if y and m:
        return f"{y:04d}-{m:02d}", "month"
    if y:
        return f"{y:04d}", "year"
    return None, "unknown"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    a = ap.parse_args()
    sid = a.source_id
    proj = load_yaml("project.yaml")
    ref_date = proj["reference_date"]
    lineage = {m["madb_id"]: m for m in proj["magazine_lineage"]}
    prefix = proj["issue_id_prefix"]

    recs = [json.loads(l) for l in open(INTERIM / f"madb_jump_issues__{sid}.jsonl", encoding="utf-8")]
    contents = collections.defaultdict(list)
    for c in read_csv(INTERIM / f"madb_jump_contents__{sid}.csv"):
        contents[c["madb_issue_id"]].append(c)

    groups = collections.defaultdict(list)
    for r in recs:
        y, n = to_int(r.get("yearDisplayed")), issue_no(r.get("issueNumberDisplayed"))
        groups[(y, n)].append(r)

    disc = []

    def add_disc(eid, field, va, vb, sev, note, sa=sid, sb=sid, status="open"):
        disc.append({"discrepancy_id": f"D-{len(disc) + 1:05d}", "entity_type": "issue", "entity_id": eid, "field": field,
                     "value_a": va, "source_a": sa, "value_b": vb, "source_b": sb, "severity": sev,
                     "status": status, "note": note})

    rows = []
    for (y, n), rs in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1] or 0)):
        rs = sorted(rs, key=lambda r: madb_local_id(r["@id"]))
        r0 = rs[0]
        mag = madb_local_id(r0["isPartOf"])
        iid = f"{prefix}-{y:04d}-{n:02d}" if y and n else f"{prefix}-UNKNOWN-{madb_local_id(r0['@id'])}"
        # merge + conflict detection over the fields we publish
        picked = {}

        def pick(field):
            if field in picked:
                return picked[field]
            vals = sorted({str(r.get(field)) for r in rs if r.get(field) not in (None, "")})
            if len(vals) > 1:
                add_disc(iid, field, vals[0], " | ".join(vals[1:]), "major" if field in ("totalVolumeNumber", "dateReleased", "monthDisplayed", "dayDisplayed") else "minor",
                         f"MADB has {len(rs)} records for this issue: " + ",".join(madb_local_id(x['@id']) for x in rs))
            picked[field] = vals[0] if vals else None
            return picked[field]
        comb_flag = pick("combinedIssue")
        comb_no = pick("issueNumberDisplayedCombined")
        pub, prec = ymd(y, pick("monthDisplayed"), pick("dayDisplayed"))
        comb_end = None
        if comb_flag:
            mc, dc = pick("monthCombined"), pick("dayCombined") or pick("dayPublishedCombined")
            if mc and dc:
                # year of the combined end date may roll over (Dec→Jan); only fill when same month or later month
                mm = to_int(mc)
                yy = y if mm >= to_int(pick("monthDisplayed") or 0) else y + 1
                comb_end, _ = ymd(yy, mc, dc)
        rel = pick("dateReleased")
        ids = [madb_local_id(x["@id"]) for x in rs]
        items = [c for i in ids for c in contents.get(i, [])]
        notes = []
        if len(rs) > 1:
            notes.append(f"MADB重複レコード{len(rs)}件を統合")
        if comb_flag and not comb_no:
            notes.append("MADB上は合併号だが相手号数の記載なし（未補完）")
        if pick("totalVolumeNumber") is None:
            notes.append("通巻番号なし")
        # 目次データの完全性区分（complete は一次資料で全項目を確認した場合のみ。現段階では付与しない）
        cov_ratio = None
        pc = to_int(str(pick("numberOfPages") or "").rstrip("p"))
        if items and pc:
            pages = set()
            for c in items:
                try:
                    a0 = int(float(c["page_start"]))
                    b0 = int(float(c["page_end"] or c["page_start"]))
                    pages |= set(range(a0, b0 + 1))
                except ValueError:
                    pass
            cov_ratio = round(len(pages) / pc, 3)
        per_rec = {tuple(sorted((c["title"], c["page_start"]) for c in contents.get(i, []))) for i in ids}
        if not items:
            cstatus = "missing"
        elif len([x for x in per_rec if x]) > 1 or (cov_ratio is not None and cov_ratio > 1.05):
            cstatus = "conflicting"
        elif cov_ratio is not None and cov_ratio < PARTIAL_THRESHOLD:
            cstatus = "partial"
        else:
            cstatus = "available_unverified"
        rows.append({
            "issue_id": iid, "magazine_id": lineage[mag]["magazine_id"], "magazine_title": lineage[mag]["title"],
            "issue_year": y, "issue_number": n,
            "combined_issue_number": f"{n}-{issue_no(comb_no)}" if comb_no and issue_no(comb_no) else None,
            "is_combined": bool(comb_flag), "cover_date": pub, "cover_date_combined_end": comb_end,
            "release_date": rel, "madb_date_released": rel, "date_precision": prec, "edition_type": "print",
            "total_volume_number": to_int(pick("totalVolumeNumber")), "volume_number": to_int(pick("volumeNumber")),
            "page_count": to_int(str(pick("numberOfPages") or "").rstrip("p")), "price": pick("price"),
            "contents_available": bool(items), "contents_item_count": len(items),
            "manga_item_count": sum(1 for c in items if c["genre"] == "マンガ作品"),
            "contents_status": cstatus, "contents_page_coverage": cov_ratio,
            "source_id": sid, "madb_issue_ids": ";".join(ids), "madb_date_published": pick("datePublished"),
            "verification_status": "secondary_archive_bibliographic",
            "release_date_source": sid if rel else None, "official_listing_id": None, "confirmed_by": sid,
            "notes": "；".join(notes) or None,
        })

    # ---- 集英社公式バックナンバー一覧（第1層）との統合・照合 ----
    ver = []
    off_path = INTERIM / "shueisha_backnumber.csv"
    if off_path.exists():
        osid = "SHUEISHA_WSJ_BACKNUMBER"
        by_key = {(r["issue_year"], r["issue_number"]): r for r in rows}
        for o in read_csv(off_path):
            if o["parse_status"] != "ok":
                continue
            y, n = int(o["issue_year"]), int(o["issue_number"])
            partner = int(o["combined_partner"]) if o["combined_partner"] else None
            iid = f"{prefix}-{y:04d}-{n:02d}"
            r = by_key.get((y, n))
            def vrec(field, value, result):
                ver.append({"verification_id": f"V-{len(ver) + 1:06d}", "entity_type": "issue", "entity_id": iid, "field": field,
                            "value": value, "source_id": osid, "source_layer": 1, "checked_at": ref_date,
                            "method": "official_backnumber_listing", "result": result})
            if r is None:
                rows.append({
                    "issue_id": iid, "magazine_id": "WSJ", "magazine_title": "週刊少年ジャンプ", "issue_year": y, "issue_number": n,
                    "combined_issue_number": f"{n}-{partner}" if partner else None, "is_combined": bool(partner),
                    "cover_date": None, "cover_date_combined_end": None, "release_date": o["release_date"],
                    "date_precision": "unknown", "edition_type": "print", "total_volume_number": None, "volume_number": None,
                    "page_count": None, "price": None, "contents_available": False, "contents_item_count": 0, "manga_item_count": 0,
                    "contents_status": "missing", "contents_page_coverage": None, "source_id": osid, "madb_issue_ids": None,
                    "madb_date_published": None, "release_date_source": osid, "official_listing_id": o["official_id"],
                    "confirmed_by": osid, "verification_status": "primary_official_listing",
                    "notes": "集英社公式バックナンバー一覧のみ（表紙表示日付・通巻・目次は未取得）",
                })
                vrec("existence", "listed", "source_only")
                continue
            r["official_listing_id"] = o["official_id"]
            r["confirmed_by"] = f"{r['confirmed_by']};{osid}"
            r["verification_status"] = "primary_official_listing"
            vrec("existence", "listed", "match")
            # 発売日
            if r["release_date"]:
                res = "match" if r["release_date"] == o["release_date"] else "mismatch"
                if res == "mismatch" and r["release_date"] == r["cover_date"]:
                    # MADB dateReleased が表紙表示日付と同値 = 別種の日付が入っている可能性。単純不一致にせず別項目で保持
                    res = "different_date_kind"
                    add_disc(iid, "release_date", r["release_date"], o["release_date"], "review",
                             "MADB dateReleased が表示日付と同値（別種の日付の可能性）。発売日は集英社公式値を採用し、MADB値は madb_date_released に保持",
                             sb=osid, status="resolved_separate_field")
                elif res == "mismatch":
                    add_disc(iid, "release_date", r["release_date"], o["release_date"], "major",
                             "MADB dateReleased と集英社公式の発売日が不一致（同種の発売日として比較）。集英社公式値を採用",
                             sb=osid, status="resolved_official_preferred")
                vrec("release_date", o["release_date"], res)
                r["release_date_status"] = res
                if res != "match":
                    r["release_date"], r["release_date_source"] = o["release_date"], osid
            else:
                r["release_date"], r["release_date_source"] = o["release_date"], osid
                vrec("release_date", o["release_date"], "filled_from_primary")
            # 合併号
            mp = int(r["combined_issue_number"].split("-")[1]) if r["combined_issue_number"] else None
            if partner or mp or r["is_combined"]:
                res = "match" if partner == mp and bool(partner) == bool(r["is_combined"]) else "mismatch"
                vrec("combined_issue_number", f"{n}-{partner}" if partner else "", res)
                if res == "mismatch":
                    if partner and not mp and r["is_combined"]:
                        r["combined_issue_number"] = f"{n}-{partner}"
                        vrec("combined_issue_number", f"{n}-{partner}", "filled_from_primary")
                    else:
                        add_disc(iid, "combined_issue_number", r["combined_issue_number"] or ("合併(相手不明)" if r["is_combined"] else "単独"),
                                 f"{n}-{partner}" if partner else "単独", "major", "MADB と集英社公式で合併号の扱いが不一致", sb=osid)
        rows.sort(key=lambda r: (r["issue_year"] or 0, r["issue_number"] or 0))
    from scripts.lib.common import MASTER as _M  # noqa: E402
    write_csv(_M / "verification_records.csv", ver,
              ["verification_id", "entity_type", "entity_id", "field", "value", "source_id", "source_layer", "checked_at", "method", "result"])

    # combined partner numbers must not also exist as their own row
    present = {(r["issue_year"], r["issue_number"]): r["issue_id"] for r in rows}
    for r in rows:
        if r["combined_issue_number"]:
            partner = to_int(r["combined_issue_number"].split("-")[1])
            if (r["issue_year"], partner) in present:
                add_disc(r["issue_id"], "combined_issue_number", r["combined_issue_number"], present[(r["issue_year"], partner)],
                         "major", "合併号の相手号数が独立した号として別レコードに存在")
    # 通巻 consistency
    by_tv = collections.defaultdict(list)
    for r in rows:
        if r["total_volume_number"] is not None:
            by_tv[r["total_volume_number"]].append(r["issue_id"])
    for tv, iids in sorted(by_tv.items()):
        if len(iids) > 1:
            add_disc(iids[0], "total_volume_number", tv, " | ".join(iids[1:]), "major", "同一通巻番号が複数の号に付与されている")
    seq = [r for r in rows if r["total_volume_number"] is not None]
    for p, q in zip(seq, seq[1:]):
        if q["total_volume_number"] <= p["total_volume_number"]:
            add_disc(q["issue_id"], "total_volume_number", q["total_volume_number"], f"{p['issue_id']}={p['total_volume_number']}",
                     "major", "号順に並べたとき通巻番号が増加していない")
    # future-date guard
    for r in rows:
        for f in ("cover_date", "release_date"):
            if r[f] and r[f] > ref_date:
                add_disc(r["issue_id"], f, r[f], ref_date, "critical", "集計基準日より未来の日付")

    # 日付の分離: publication_date（発行日）は明示的な発行日フィールドを持つ資料が無いため null。
    # timeline_date は発売日を原則とし、無い場合のみ表示日付で代替し basis を明示する。
    for r in rows:
        r.setdefault("publication_date", None)
        r.setdefault("madb_date_released", None)
        if not r.get("release_date_status"):
            r["release_date_status"] = ("official_only" if r["release_date_source"] == "SHUEISHA_WSJ_BACKNUMBER"
                                        else "madb_only_unverified" if r["release_date"] else None)
        if r["release_date"]:
            r["timeline_date"], r["timeline_date_basis"], r["timeline_date_precision"] = r["release_date"], "release_date", "day"
        elif r["cover_date"]:
            r["timeline_date"], r["timeline_date_basis"], r["timeline_date_precision"] = r["cover_date"], "cover_date_substitute", r["date_precision"]
        else:
            r["timeline_date"], r["timeline_date_basis"], r["timeline_date_precision"] = None, "unknown", "unknown"
    write_csv(MASTER / "issue_master.csv", rows, ISSUE_FIELDS)
    write_json(MASTER / "issue_master.json", rows)

    # ---- coverage ----
    # 1) 号数連続性: 各年 1..最大号数 のうち、単独号・合併号相手のどちらにも現れない号数
    # 2) 発行日間隔: 連続する号の表示日付の間隔が刊行サイクル+合併号で説明できないもの
    # 3) 通巻番号の欠番: 情報提供のみ（増刊号等が通巻を消費している可能性があり、
    #    欠号の証拠としては扱わない。未検証）
    # 期待号数（分母）はMADBからは確定できないため算出しない。
    import datetime as _dt
    weekly_from = "1969-11-03"
    seq_all = sorted(rows, key=lambda r: (r["issue_year"], r["issue_number"]))
    # 通巻の外れ値（前後の号と単調増加しない値）は欠番計算から除く
    tv_rows = [r for r in seq_all if r["total_volume_number"] is not None]
    outliers = set()
    for i, r in enumerate(tv_rows):
        prev_tv = tv_rows[i - 1]["total_volume_number"] if i > 0 else None
        next_tv = tv_rows[i + 1]["total_volume_number"] if i + 1 < len(tv_rows) else None
        t = r["total_volume_number"]
        if (prev_tv is not None and t <= prev_tv) and (next_tv is None or t >= next_tv or (i > 1 and tv_rows[i - 2]["total_volume_number"] < next_tv)):
            outliers.add(r["issue_id"])
        elif next_tv is not None and t >= next_tv and prev_tv is not None and prev_tv < next_tv:
            outliers.add(r["issue_id"])
    clean_tv = sorted(r["total_volume_number"] for r in tv_rows if r["issue_id"] not in outliers)
    clean_set = set(clean_tv)
    # 欠番は「隣接する観測号の年差が1以内」の区間だけで数える（資料が何年も欠けている区間は収録範囲外として別扱い）
    clean_rows = [r for r in tv_rows if r["issue_id"] not in outliers]
    missing_tv = []
    for p_, q_ in zip(clean_rows, clean_rows[1:]):
        if q_["issue_year"] - p_["issue_year"] <= 1:
            missing_tv += [t for t in range(p_["total_volume_number"] + 1, q_["total_volume_number"]) if t not in clean_set]
    date_gaps = []
    for p, q in zip(seq_all, seq_all[1:]):
        if not (p["cover_date"] and q["cover_date"] and p["date_precision"] == q["date_precision"] == "day"):
            continue
        if p["issue_year"] != q["issue_year"]:
            continue  # 年またぎは表紙日付の慣行（新年1号）で間隔が乱れるため日付では判定しない
        d = (_dt.date.fromisoformat(q["cover_date"]) - _dt.date.fromisoformat(p["cover_date"])).days
        weekly = p["cover_date"] >= weekly_from
        base = 7 if weekly else 21
        allowed = base * (2 if p["is_combined"] else 1)
        if d > allowed or d <= 0:
            date_gaps.append({"after": p["issue_id"], "before": q["issue_id"], "days": d, "allowed_days": allowed,
                              "era": "weekly" if weekly else "semimonthly"})
    for g in date_gaps:
        add_disc(g["before"], "cover_date", g["days"], f"allowed<={g['allowed_days']} after {g['after']}", "review",
                 "同年内の連続する号の表示日付間隔が刊行サイクル（合併号考慮）で説明できない。合併号フラグ欠落または日付誤りの可能性")
    ref_year = int(ref_date[:4])
    per_year = []
    for yv in range(1968, ref_year + 1):
        yr = [r for r in rows if r["issue_year"] == yv]
        covered = set(r["issue_number"] for r in yr) | {to_int(r["combined_issue_number"].split("-")[1]) for r in yr if r["combined_issue_number"]}
        max_no = max(covered) if covered else None
        missing_nums = [k for k in range(1, max_no + 1) if k not in covered] if max_no else []
        tvy = sorted(r["total_volume_number"] for r in yr if r["total_volume_number"] is not None and r["issue_id"] not in outliers)
        gaps_tv = [t for t in missing_tv if tvy and tvy[0] < t < tvy[-1]]
        gaps_dt = [g for g in date_gaps if g["after"].startswith(f"{prefix}-{yv}-")]
        # 年末の連続性: 当年最終号と翌年1号の通巻が連続しているか
        nxt = [r for r in rows if r["issue_year"] == yv + 1 and r["issue_number"] == 1]
        last = max(yr, key=lambda r: r["issue_number"]) if yr else None
        if last and nxt and last["total_volume_number"] is not None and nxt[0]["total_volume_number"] is not None \
                and last["issue_id"] not in outliers and nxt[0]["issue_id"] not in outliers:
            diff = nxt[0]["total_volume_number"] - last["total_volume_number"]
            year_end = "continuous_by_total_volume" if diff == 1 else f"total_volume_gap_{diff - 1}"
        elif last and nxt and last["release_date"] and nxt[0]["release_date"]:
            # 通巻が無い年は発売日の間隔で評価（週刊: 7日、合併号は14日。祝日等の前倒し・後ろ倒しに3日の余裕）
            d = (_dt.date.fromisoformat(nxt[0]["release_date"]) - _dt.date.fromisoformat(last["release_date"])).days
            allowed = 7 * (2 if last["is_combined"] else 1) + 3
            year_end = "continuous_by_release_date" if 0 < d <= allowed else f"release_date_gap_{d}d"
        elif last and not nxt and yv == ref_year:
            year_end = "after_reference_date"
        else:
            year_end = "not_evaluable"
        if not yr:
            status = "no_data_in_source"
        elif missing_nums or gaps_dt or year_end.startswith(("total_volume_gap", "release_date_gap")):
            status = "gaps_detected"
        else:
            status = "no_gap_detected"
        per_year.append({
            "year": yv, "observed_physical_issues": len(yr),
            "observed_with_contents": sum(1 for r in yr if r["contents_available"]),
            "contents_status_counts": dict(sorted(collections.Counter(r["contents_status"] for r in yr).items())),
            "first_issue_number_seen": min(covered) if covered else None, "max_issue_number_seen": max_no,
            "last_cover_date_seen": max((r["cover_date"] for r in yr if r["cover_date"]), default=None),
            "last_release_date_seen": max((r["release_date"] for r in yr if r["release_date"]), default=None),
            "issue_numbers_not_seen_below_max": missing_nums,
            "cover_date_gaps": gaps_dt,
            "year_end_check": year_end,
            "total_volume_gaps_inside_year_informational": gaps_tv,
            "expected_physical_issues": None,
            "status": status,
        })
    decades = []
    for d0 in range(1960, ref_year // 10 * 10 + 10, 10):
        ys = [p for p in per_year if d0 <= p["year"] < d0 + 10]
        if not ys:
            continue
        decades.append({
            "decade": f"{d0}s", "years": [ys[0]["year"], ys[-1]["year"]],
            "observed_physical_issues": sum(p["observed_physical_issues"] for p in ys),
            "observed_with_contents": sum(p["observed_with_contents"] for p in ys),
            "contents_status_counts": dict(sorted(sum((collections.Counter(p["contents_status_counts"]) for p in ys), collections.Counter()).items())),
            "years_no_data": [p["year"] for p in ys if p["status"] == "no_data_in_source"],
            "years_gaps_detected": [p["year"] for p in ys if p["status"] == "gaps_detected"],
            "years_no_gap_detected": [p["year"] for p in ys if p["status"] == "no_gap_detected"],
            "years_year_end_not_evaluable": [p["year"] for p in ys if p["observed_physical_issues"] and p["year_end_check"] == "not_evaluable"],
            "missing_issue_numbers": sum(len(p["issue_numbers_not_seen_below_max"]) for p in ys),
            "cover_date_gaps": len({(g["after"], g["before"]) for p in ys for g in p["cover_date_gaps"]}),
            "total_volume_gaps_informational": sum(len(p["total_volume_gaps_inside_year_informational"]) for p in ys),
        })
    tvs = clean_tv
    coverage = {
        "source_id": sid, "reference_date": ref_date,
        "physical_issues_in_master": len(rows), "madb_issue_records": len(recs),
        "issues_with_contents": sum(1 for r in rows if r["contents_available"]),
        "contents_holding_rate": {"numerator": sum(1 for r in rows if r["contents_available"]), "denominator": len(rows),
                                  "denominator_basis": "issue_master収録号（創刊〜基準日の全号ではない）"},
        "contents_completeness_confirmed_rate": {"numerator": sum(1 for r in rows if r["contents_status"] == "complete"),
                                                 "denominator": len(rows), "note": "complete は一次資料で全項目確認した号のみ"},
        "contents_status_counts": dict(sorted(collections.Counter(r["contents_status"] for r in rows).items())),
        "contents_items": sum(r["contents_item_count"] for r in rows),
        "first_issue": seq_all[0]["issue_id"] if rows else None, "last_issue": seq_all[-1]["issue_id"] if rows else None,
        "last_cover_date_in_source": max((r["cover_date"] for r in rows if r["cover_date"]), default=None),
        "total_volume_number_range_clean": [tvs[0], tvs[-1]] if tvs else None,
        "total_volume_number_outlier_issues": sorted(outliers),
        "total_volume_numbers_missing_informational": missing_tv,
        "total_volume_note": "通巻欠番は増刊号等が通巻を消費している可能性があり、本誌欠号の証拠としては扱わない（未検証）。",
        "issue_capture_rate_to_reference_date": None,
        "issue_capture_rate_note": "創刊〜集計基準日までの全発行号数（分母）は未確定のため捕捉率は算出しない。号数連続性・発行日間隔による欠落検出結果を報告する。",
        "open_discrepancies": sum(1 for d in disc if d["status"] == "open"),
        "per_decade": decades, "per_year": per_year,
    }
    # 号別の欠損一覧（発行号）と目次欠損・完全性一覧
    gaps = []
    for py in per_year:
        y = py["year"]
        if py["status"] == "no_data_in_source":
            gaps.append({"year": y, "gap_type": "no_issue_data_in_source", "issue_ref": "", "detail": "この年の号レコードがMADBにない"})
            continue
        for n in py["issue_numbers_not_seen_below_max"]:
            gaps.append({"year": y, "gap_type": "issue_number_not_seen", "issue_ref": f"{prefix}-{y:04d}-{n:02d}", "detail": ""})
        if py["year_end_check"] == "not_evaluable":
            gaps.append({"year": y, "gap_type": "year_end_not_evaluable", "issue_ref": "", "detail": f"最大号数 {py['max_issue_number_seen']} 以降の有無は通巻で確認できない"})
        elif py["year_end_check"].startswith("total_volume_gap"):
            gaps.append({"year": y, "gap_type": "year_end_total_volume_gap", "issue_ref": "", "detail": py["year_end_check"]})
        for g in py["cover_date_gaps"]:
            gaps.append({"year": y, "gap_type": "cover_date_gap_review", "issue_ref": g["before"],
                         "detail": f"{g['after']}→{g['before']} {g['days']}日 (許容{g['allowed_days']}日)"})
        for t in py["total_volume_gaps_inside_year_informational"]:
            gaps.append({"year": y, "gap_type": "total_volume_number_gap_unresolved", "issue_ref": "", "detail": f"通巻{t}"})
    last_seen = seq_all[-1] if seq_all else None
    if last_seen:
        gaps.append({"year": last_seen["issue_year"], "gap_type": "after_source_coverage", "issue_ref": last_seen["issue_id"],
                     "detail": f"{last_seen['issue_id']}（{last_seen['cover_date']}）より後〜{ref_date}はこの資料に収録なし"})
    write_csv(REPORTS / "issue_gaps.csv", gaps, ["year", "gap_type", "issue_ref", "detail"])
    cg = [{"issue_id": r["issue_id"], "contents_status": r["contents_status"], "contents_page_coverage": r["contents_page_coverage"],
           "contents_item_count": r["contents_item_count"], "manga_item_count": r["manga_item_count"]}
          for r in rows if r["contents_status"] != "available_unverified"]
    write_csv(REPORTS / "contents_gaps.csv", cg, ["issue_id", "contents_status", "contents_page_coverage", "contents_item_count", "manga_item_count"])
    coverage["open_discrepancies"] = sum(1 for d in disc if d["status"] == "open")
    write_json(REPORTS / "coverage.json", coverage)
    write_csv(REPORTS / "discrepancies.csv", disc, DISC_FIELDS)
    write_csv(MASTER / "discrepancies.csv", disc, DISC_FIELDS)
    print(f"issues={len(rows)} discrepancies={len(disc)} tv_range={coverage['total_volume_number_range_clean']} missing_tv={len(missing_tv)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
