"""Inspect Twiggy Genie v1 with Python 3.12+. Use --extract to copy verified inputs."""

import argparse
import csv
import hashlib
import json
import stat
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "1797832421911-twiggy_genie_v1.zip"
# Fingerprint of the supplied local file, not a publisher signature.
SHA256 = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
RAW = ROOT / "data" / "raw"
FILES = ("README.md", "restaurants.json", "restaurants.csv",
         "dishes.json", "dishes.csv", "intents.json")


def prepare(extract):
    """Accept only the six regular files in the inspected archive. Never overwrite."""
    for path in (RAW.parent, RAW, *(RAW / name for name in FILES)):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Refusing link at {path}")
    if not ARCHIVE.is_file() and not extract:
        return "Raw inputs only, archive verification skipped"
    with ARCHIVE.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256:
            raise ValueError("Unexpected archive SHA-256. Inspect the new version first.")
        source.seek(0)
        with ZipFile(source) as archive:
            names = {f"twiggy_genie_v1/{name}": RAW / name for name in FILES}
            if sorted(archive.namelist()) != sorted(names):
                raise ValueError("Unexpected, missing or duplicate members")
            if any(not stat.S_ISREG(i.external_attr >> 16) for i in archive.infolist()):
                raise ValueError("Expected regular files only")
            # Reading each complete member verifies its CRC before any writes.
            contents = {path: archive.read(name) for name, path in names.items()}
    for path, data in contents.items():
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Local copy differs from archive: {path.name}")
        if not path.exists() and not extract:
            raise FileNotFoundError(f"{path.name} is missing. Run with --extract.")
    if extract:
        RAW.mkdir(parents=True, exist_ok=True)
        for path, data in contents.items():
            if not path.exists():
                with path.open("xb") as dest:
                    dest.write(data)
    if any(path.read_bytes() != data for path, data in contents.items()):
        raise ValueError("Copy verification failed")
    return f"Six byte-identical members, archive SHA-256 {SHA256}"


def load_json(table):
    return json.loads((RAW / f"{table}.json").read_text(encoding="utf-8-sig"))


def load_csv(table):
    with (RAW / f"{table}.csv").open(encoding="utf-8-sig", newline="") as src:
        rows = list(csv.DictReader(src))
    for row in rows:
        for key, value in row.items():
            if key in {"is_open", "jain_friendly"}:
                row[key] = {"True": True, "False": False}[value]
            elif key in {"price_band", "price", "prep_minutes", "spice_level"}:
                row[key] = int(value)
            elif key in {"rating", "lat", "lng"}:
                row[key] = float(value)
            elif key == "allergens":
                row[key] = value.split(";") if value else []
    return rows


def canonical(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False)


def frequencies(values):
    return dict(sorted(Counter(values).items()))


def stats(values):
    return dict(min=min(values), max=max(values), mean=round(mean(values), 3),
                median=median(values))


def field_types(rows):
    result = {}
    for key in sorted(set().union(*(row.keys() for row in rows))):
        values = [row[key] for row in rows if key in row]
        result[key] = dict(types=frequencies(type(v).__name__ for v in values),
                           absent=len(rows) - len(values),
                           null_or_blank=sum(v is None or (isinstance(v, str) and not v.strip())
                                             for v in values))
    return result


def overview(rows, expected):
    ids = Counter(row["id"] for row in rows)
    without_id = [{k: v for k, v in row.items() if k != "id"} for row in rows]
    return dict(rows=len(rows), unique_ids=len(ids),
                duplicate_ids=[key for key, n in ids.items() if n > 1],
                missing_ids=sorted(expected - ids.keys()), extra_ids=sorted(ids.keys() - expected),
                duplicate_rows=len(rows) - len(set(map(canonical, rows))),
                repeats_ignoring_id=len(rows) - len(set(map(canonical, without_id))),
                fields=field_types(rows))


def compare(rows, other):
    left, right = (Counter(map(canonical, x)) for x in (rows, other))
    return dict(csv_rows=len(other), equal=left == right,
                same_order=list(map(canonical, rows)) == list(map(canonical, other)),
                json_only=sum((left - right).values()), csv_only=sum((right - left).values()))
