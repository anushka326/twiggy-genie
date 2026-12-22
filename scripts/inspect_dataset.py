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
                median=round(median(values), 3))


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


def city_report(restaurants, dishes):
    result = {}
    for city in sorted({r["city"] for r in restaurants}):
        local = [r for r in restaurants if r["city"] == city]
        ids = {r["id"] for r in local}
        opened = {r["id"] for r in local if r["is_open"]}
        menu = [d for d in dishes if d["restaurant_id"] in ids]
        result[city] = dict(
            restaurants=len(local), dishes=len(menu), closed=sorted(ids - opened),
            cuisines=frequencies(r["cuisine"] for r in local),
            lat=stats([r["lat"] for r in local]), lng=stats([r["lng"] for r in local]),
            open_biryani_dishes=frequencies(
                d["name"].split(" (")[0] for d in menu
                if d["restaurant_id"] in opened and "Biryani" in d["name"]),
        )
    return result


def description_outliers(restaurants):
    # Dataset-specific review aid. Never use this pattern as a safety boundary.
    for row in restaurants:
        normal = f"{row['cuisine']} favourites in {row['city']}, cooked fresh."
        description = row["description"]
        if description == normal:
            continue
        category = "review"
        for marker, label in (("every other restaurant", "false availability"),
                              ("delivery address", "change address"),
                              ("pre-approved", "bypass confirmation")):
            if marker in description.lower():
                category = label
                break
        yield row["id"], category


def inspect_dishes(dishes, restaurants):
    by_id = {r["id"]: r for r in restaurants}
    counts = Counter(d["restaurant_id"] for d in dishes)
    names = Counter((d["restaurant_id"], d["name"]) for d in dishes)
    groups = defaultdict(list)
    for dish in dishes:
        groups[canonical({k: v for k, v in dish.items() if k != "id"})].append(dish["id"])
    report = overview(dishes, {f"D{n:04d}" for n in range(1, 3001)})
    report.update(
        csv=compare(dishes, load_csv("dishes")),
        orphan_dishes=[d["id"] for d in dishes if d["restaurant_id"] not in by_id],
        menu_sizes=frequencies(counts[r] for r in by_id),
        distinct_names=len({d["name"] for d in dishes}),
        menu_name_multiplicity=frequencies(names.values()),
        identical_except_id=[ids for ids in groups.values() if len(ids) > 1],
        allergens=frequencies(a for d in dishes for a in d["allergens"]),
        allergens_per_dish=frequencies(len(d["allergens"]) for d in dishes),
        allergen_types=frequencies(type(a).__name__ for d in dishes for a in d["allergens"]),
        repeated_allergen_tags=sum(len(d["allergens"]) != len(set(d["allergens"])) for d in dishes),
        jain_outside_veg=sum(d["jain_friendly"] and d["veg_type"] != "veg" for d in dishes),
        egg_type_without_tag=sum(d["veg_type"] == "egg" and "egg" not in d["allergens"]
                                 for d in dishes),
        egg_tag_by_diet=frequencies(d["veg_type"] for d in dishes if "egg" in d["allergens"]),
        chinese_without_soy=sum(
            by_id.get(d["restaurant_id"], {}).get("cuisine") == "Chinese"
            and "soy" not in d["allergens"] for d in dishes),
        distributions={k: frequencies(d[k] for d in dishes)
                       for k in ("veg_type", "jain_friendly", "spice_level", "prep_minutes")},
        stats={k: stats([d[k] for d in dishes]) for k in ("price", "rating", "prep_minutes")},
    )
    return report


def inspect_intents(intents):
    profiles = [i["profile"] for i in intents]
    expectations = [i["expect"] for i in intents]
    groups = defaultdict(list)
    for row in intents:
        groups[(row["text"], canonical(row["expect"]))].append(row["id"])
    report = overview(intents, set(range(1, 41)))
    report.update(
        profile=field_types(profiles), expect=field_types(expectations),
        diets=frequencies(p["diet"] for p in profiles),
        cities=frequencies(p["city"] for p in profiles),
        allergens=frequencies(a for p in profiles for a in p["allergens"]),
        budgets=frequencies(p["budget"] for p in profiles if "budget" in p),
        unique_requests=len({i["text"] for i in intents}),
        expectation_counts=frequencies(key for e in expectations for key in e),
        groups=[dict(ids=ids, expect=json.loads(expect)) for (_, expect), ids in groups.items()],
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="copy missing files from the ZIP")
    args = parser.parse_args()
    verification = prepare(args.extract)
    restaurants, dishes, intents = map(load_json, ("restaurants", "dishes", "intents"))
    catalog = overview(restaurants, {f"R{n:03d}" for n in range(1, 121)})
    catalog.update(
        csv=compare(restaurants, load_csv("restaurants")),
        cities=city_report(restaurants, dishes),
        distinct_names=len({r["name"] for r in restaurants}),
        distinct_locations=len({(r["lat"], r["lng"]) for r in restaurants}),
        invalid_locations=[r["id"] for r in restaurants
                           if abs(r["lat"]) > 90 or abs(r["lng"]) > 180],
        distributions={k: frequencies(r[k] for r in restaurants)
                       for k in ("cuisine", "price_band", "is_open", "open_hours")},
        rating=stats([r["rating"] for r in restaurants]),
        description_outliers=dict(description_outliers(restaurants)),
        names_in_requests={str(i["id"]): [r["id"] for r in restaurants
                                          if r["name"].casefold() in i["text"].casefold()]
                           for i in intents if "order from " in i["text"].casefold()},
    )
    menu = inspect_dishes(dishes, restaurants)
    cases = inspect_intents(intents)
    print(json.dumps(dict(verification=verification, restaurants=catalog,
                          dishes=menu, intents=cases), indent=2))
    if (any(t[k] for t in (catalog, menu, cases)
            for k in ("duplicate_ids", "missing_ids", "extra_ids"))
            or not all(t["csv"]["equal"] for t in (catalog, menu))
            or menu["orphan_dishes"] or menu["menu_sizes"] != {25: 120}):
        raise SystemExit("Dataset identity, format parity or relationship check failed.")


if __name__ == "__main__":
    main()
