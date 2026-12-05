"""Fetch MADB official dataset files into data/raw/madb/<source_id>/ and record a manifest.

Modes (pick one):
  --git-repo PATH          Copy the json-ld zips from a clone of github.com/mediaarts-db/dataset (ver1.1 files).
  --release-dir DIR        Verify + copy release assets the user downloaded (e.g. ~/Downloads).
  --release-download       Download release assets from GitHub (needs network access to github.com).

Every file is hashed (SHA-256). Release assets are checked against the digests recorded in
config/sources.yaml (published by the GitHub API); a mismatch aborts. Raw files are never committed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.lib.common import RAW, REFERENCE, load_yaml, sha256_file, write_json  # noqa: E402

MANIFEST = REFERENCE / "fetch_manifest.json"
GIT_FILES = [  # 旧命名 (ver1.1): cm102=雑誌各号, cm105=雑誌, cm106=雑誌掲載履歴
    "data/json-ld/metadata_cm-item_cm102_json.zip",
    "data/json-ld/metadata_cm-col_cm105_json.zip",
    "data/json-ld/metadata_cm-col_cm106_json.zip",
]
RELEASE_URL = "https://github.com/mediaarts-db/dataset/releases/download/{tag}/{name}"
USER_AGENT = "jump-chronicle-fetch/1.0 (+research; low-rate)"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"files": [], "errors": []}


def save_manifest(m: dict) -> None:
    m["files"].sort(key=lambda r: (r["source_id"], r["file_name"]))
    write_json(MANIFEST, m)


def upsert(m: dict, rec: dict) -> None:
    m["files"] = [r for r in m["files"] if not (r["source_id"] == rec["source_id"] and r["file_name"] == rec["file_name"])]
    m["files"].append(rec)


def from_git_repo(repo: Path, m: dict) -> None:
    sid = "MADB_DATASET_V1_1"
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    dest = RAW / "madb" / sid
    dest.mkdir(parents=True, exist_ok=True)
    for rel in GIT_FILES:
        src = repo / rel
        out = dest / src.name
        shutil.copyfile(src, out)
        upsert(m, {
            "source_id": sid, "file_name": src.name,
            "source_url": f"https://github.com/mediaarts-db/dataset/blob/{commit}/{rel}",
            "version": f"ver1.1 / commit {commit}", "fetched_at": now(),
            "bytes": out.stat().st_size, "sha256": sha256_file(out), "expected_sha256": None,
            "verified": None, "license": "MADB dataset README 1.2 (自由な二次利用可)",
        })
        print("copied", out)


def release_assets(cfg: dict) -> tuple[str, str, dict]:
    src = next(s for s in cfg["sources"] if s["source_id"] == "MADB_DATASET_1_2_22")
    tag = src["url"].rsplit("/", 1)[-1]
    return src["source_id"], tag, src["assets"]


def verify_and_store(sid: str, tag: str, name: str, path: Path, exp: dict, m: dict, how: str) -> bool:
    dest = RAW / "madb" / sid
    dest.mkdir(parents=True, exist_ok=True)
    got = sha256_file(path)
    ok = got == exp["sha256"] and path.stat().st_size == exp["size"]
    rec = {"source_id": sid, "file_name": name, "source_url": RELEASE_URL.format(tag=tag, name=name),
           "version": f"release {tag}", "fetched_at": now(), "bytes": path.stat().st_size, "sha256": got,
           "expected_sha256": exp["sha256"], "verified": ok, "license": "MADB dataset README 1.2 (自由な二次利用可)",
           "access_method": how}
    if not ok:
        m["errors"].append({"at": now(), "file_name": name, "error": "sha256/size mismatch", "got": got})
        print("MISMATCH", name, file=sys.stderr)
        return False
    if path.resolve() != (dest / name).resolve():
        shutil.copyfile(path, dest / name)
    upsert(m, rec)
    print("verified", name)
    return True


def from_release_dir(d: Path, m: dict) -> int:
    sid, tag, assets = release_assets(load_yaml("sources.yaml"))
    bad = 0
    for name, exp in assets.items():
        p = d / name
        if not p.exists():
            m["errors"].append({"at": now(), "file_name": name, "error": f"not found in {d}"})
            print("missing", name, file=sys.stderr)
            bad += 1
            continue
        bad += 0 if verify_and_store(sid, tag, name, p, exp, m, "user-downloaded release asset") else 1
    return bad


def download(m: dict, retries: int = 3, pause: float = 2.0) -> int:
    sid, tag, assets = release_assets(load_yaml("sources.yaml"))
    tmp = RAW / "madb" / "_download"
    tmp.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, exp in assets.items():
        cached = RAW / "madb" / sid / name
        if cached.exists() and sha256_file(cached) == exp["sha256"]:
            print("cached", name)
            continue
        url = RELEASE_URL.format(tag=tag, name=name)
        for attempt in range(1, retries + 1):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=120) as r, open(tmp / name, "wb") as f:
                    shutil.copyfileobj(r, f)
                break
            except Exception as e:  # noqa: BLE001
                m["errors"].append({"at": now(), "file_name": name, "error": repr(e), "attempt": attempt})
                time.sleep(pause * attempt)
        else:
            bad += 1
            continue
        bad += 0 if verify_and_store(sid, tag, name, tmp / name, exp, m, "download") else 1
        time.sleep(pause)  # rate limit
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--git-repo", type=Path)
    g.add_argument("--release-dir", type=Path)
    g.add_argument("--release-download", action="store_true")
    a = ap.parse_args()
    m = load_manifest()
    bad = 0
    if a.git_repo:
        from_git_repo(a.git_repo, m)
    elif a.release_dir:
        bad = from_release_dir(a.release_dir, m)
    else:
        bad = download(m)
    save_manifest(m)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
