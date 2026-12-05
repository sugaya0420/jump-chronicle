"""Shared helpers: paths, config loading, hashing, deterministic CSV/JSON writing."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
MASTER = DATA / "master"
REFERENCE = DATA / "reference"
REPORTS = ROOT / "reports"


def load_yaml(name: str) -> dict:
    with open(CONFIG / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n", extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fieldnames})


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=False)
        f.write("\n")


def madb_local_id(uri_or_id) -> str | None:
    """'https://mediaarts-db.bunka.go.jp/id/C119459' -> 'C119459' (namespace-independent)."""
    if uri_or_id is None:
        return None
    if isinstance(uri_or_id, dict):
        uri_or_id = uri_or_id.get("@id")
    s = str(uri_or_id)
    return s.rstrip("/").rsplit("/", 1)[-1]


def plain_value(v):
    """MADB values are str | {'@value','@language'} | list thereof.
    Returns (main, reading) where reading is the ja-hrkt variant if present."""
    if v is None:
        return None, None
    items = v if isinstance(v, list) else [v]
    main, reading = [], []
    for it in items:
        if isinstance(it, dict):
            if it.get("@language") == "ja-hrkt":
                reading.append(str(it.get("@value")))
            else:
                main.append(str(it.get("@value", it.get("@id"))))
        else:
            main.append(str(it))
    return (" ／ ".join(main) or None), (" ／ ".join(reading) or None)
