"""Run the reproducible pipeline for one MADB source snapshot.

  python scripts/run_pipeline.py --source-id MADB_DATASET_V1_1
(raw files must already be in data/raw/madb/<source_id>/ — see scripts/fetch/fetch_madb.py)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ["scripts/normalize/extract_madb_jump.py", "--source-id", "{sid}"],
    ["scripts/normalize/build_issue_master.py", "--source-id", "{sid}"],
    ["scripts/normalize/build_reference_tables.py"],
    ["scripts/normalize/build_work_candidates.py", "--source-id", "{sid}"],
    ["scripts/normalize/build_phase4.py", "--source-id", "{sid}"],
    ["scripts/normalize/parse_wikipedia_list.py"],
    ["scripts/normalize/parse_zebrack_index.py"],
    ["scripts/reconcile/reconcile_candidates.py", "--source-id", "{sid}"],
    ["scripts/normalize/build_wiki_master.py", "--source-id", "{sid}"],
    ["scripts/validate/validate_master.py"],
    ["scripts/export/render_reports.py"],
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-id", required=True)
    a = ap.parse_args()
    for step in STEPS:
        cmd = [sys.executable] + [s.format(sid=a.source_id) for s in step]
        print("+", " ".join(cmd[1:]), flush=True)
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
