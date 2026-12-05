"""Generate config-driven reference tables: source_master, source_dependencies, genre_master,
and empty-with-header placeholders for tables whose content starts in later phases."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import MASTER, load_yaml, write_csv  # noqa: E402

SOURCE_FIELDS = ["source_id", "name", "layer", "publisher", "url", "version", "access_method", "license",
                 "redistribution_of_raw", "derived_from", "independent_research", "status", "note"]
DEP_FIELDS = ["source_id", "depends_on", "relation", "note"]

# header-only tables (filled in Phase 4+). Defined in docs/data_dictionary.md
PLACEHOLDERS = {
    "manga_master.csv": ["manga_id", "canonical_title", "title_reading", "first_issue_id", "last_issue_id", "start_date",
                         "end_date", "date_precision", "serialization_status", "serialization_type", "elapsed_duration_days",
                         "elapsed_duration_years", "published_issue_count", "primary_genre_id", "key_color",
                         "verification_level", "notes", "last_verified_at"],
    "author_master.csv": ["author_id", "canonical_name", "name_reading", "notes"],
    "manga_authors.csv": ["manga_id", "author_id", "role", "credited_name", "source_id"],
    "publication_records.csv": ["publication_id", "manga_id", "issue_id", "raw_title", "chapter_number", "chapter_title",
                                "publication_type", "page_start", "source_id", "verification_status"],
    "serialization_periods.csv": ["period_id", "manga_id", "period_type", "start_issue_id", "end_issue_id", "start_date",
                                  "end_date", "source_id", "verification_status"],
    "manga_genres.csv": ["manga_id", "genre_id", "is_primary", "basis", "classified_by", "review_status"],
    "color_master.csv": ["manga_id", "color_hex", "reason", "review_status"],
    "title_aliases.csv": ["manga_id", "alias", "alias_type", "source_id"],
    "verification_records.csv": ["verification_id", "entity_type", "entity_id", "field", "value", "source_id",
                                 "source_layer", "checked_at", "method", "result"],
    "excluded_candidates.csv": ["candidate_id", "raw_title", "reason", "first_issue_id", "source_id", "review_status"],
}


def main() -> int:
    srcs = load_yaml("sources.yaml")["sources"]
    write_csv(MASTER / "source_master.csv", sorted(srcs, key=lambda s: s["source_id"]), SOURCE_FIELDS)
    deps = [
        {"source_id": "MADB_DATASET_V1_1", "depends_on": "MADB", "relation": "snapshot_of", "note": "MADB本体のスナップショット"},
        {"source_id": "MADB_DATASET_1_2_22", "depends_on": "MADB", "relation": "snapshot_of",
         "note": "MADB本体のスナップショット。V1_1とは独立資料として数えない"},
        {"source_id": "JAJANKEN", "depends_on": "MADB", "relation": "primarily_derived_from",
         "note": "サイト自己申告。MADB欠落分のみ独自補完（本誌・ネット・コミックス）。項目ごとの由来は区別不能"},
        {"source_id": "SHUEISHA_WSJ_BACKNUMBER", "depends_on": "publisher", "relation": "official_publisher_listing",
         "note": "MADBとは独立（出版社自身の公表）"},
        {"source_id": "WIKIPEDIA_WSJ_LIST", "depends_on": "NISHIMURA_MANGA_HENSHUJUTSU_LIST", "relation": "cites_as_reference",
         "note": "参考文献に西村繁男『まんが編集術』巻末全作品リスト（〜1998年）と本誌各号。MADB由来の記載なし。編集者・時期ごとの依拠資料は区別不能"},
    ]
    write_csv(MASTER / "source_dependencies.csv", deps, DEP_FIELDS)
    genres = load_yaml("genres.yaml")["genres"]
    write_csv(MASTER / "genre_master.csv", [dict(g, kind="project_editorial") for g in genres], ["genre_id", "name", "kind"])
    for name, fields in PLACEHOLDERS.items():
        p = MASTER / name
        if not p.exists():
            write_csv(p, [], fields)
    print("reference tables written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
