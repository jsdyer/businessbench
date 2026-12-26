"""Collect the latest complete ISED Financial Performance Data annual edition."""

import csv
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import re
import tempfile
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = "https://open.canada.ca/data/api/3/action/"
SEARCH = (
    API
    + "package_search?"
    + urlencode(
        {"q": "Financial Performance Data", "fq": "organization:ic", "rows": 70}
    )
)
MISSING = {"", "..", "x", "F", "9999", "9999.9", "99999.9", "999999"}
GEO = {
    "00": "Canada",
    "10": "Newfoundland and Labrador",
    "11": "Prince Edward Island",
    "12": "Nova Scotia",
    "13": "New Brunswick",
    "15": "Atlantic Canada",
    "24": "Quebec",
    "35": "Ontario",
    "46": "Manitoba",
    "47": "Saskatchewan",
    "48": "Alberta",
    "49": "Prairies",
    "59": "British Columbia",
    "60": "Yukon",
    "61": "Northwest Territories",
    "62": "Nunavut",
    "63": "Territories combined",
}
RANGES = {"313233": "31-33", "444500": "44-45", "484900": "48-49"}
# Numbered entries are intentionally validated against each year's actual bilingual heading.
COSTS = [
    (122, "total expenses"),
    (129, "net profit/loss"),
    (3, "cost of sales"),
    (38, "operating expenses"),
    (73, "rent"),
]


def fetch(url, path, limit):
    if (
        urlsplit(url).hostname
        not in {"ised-isde.canada.ca", "www.ised-isde.canada.ca", "open.canada.ca"}
        or urlsplit(url).scheme != "https"
    ):
        raise ValueError("Expected an official HTTPS publisher URL")
    req = Request(
        url,
        headers={
            "User-Agent": "CoolCode Business Bench source check (+https://coolcode.ca/businessbench/)"
        },
    )
    with urlopen(req, timeout=90) as incoming, path.open("wb") as outgoing:
        count = 0
        while block := incoming.read(1024 * 1024):
            count += len(block)
            if count > limit:
                raise ValueError("Publisher download exceeds size limit")
            outgoing.write(block)
        if not count or (incoming.headers.get("Content-Length") and count != int(incoming.headers["Content-Length"])):
            raise ValueError(f"Incomplete download for {path.name}")


def discover(packages):
    matches = []
    for item in packages:
        title = item.get("title", "")
        year = re.fullmatch(
            r"Financial Performance Data\s*\(?((?:19|20)\d{2})\)?", title, re.I
        )
        if year and item.get("organization", {}).get("name") == "ic":
            matches.append((int(year[1]), item))
    if not matches:
        raise ValueError("No ISED financial performance edition found")
    return max(matches, key=lambda pair: pair[0])


def urls_for(item, year):
    def find(prefix, suffix="csv"):
        choices = [
            r["url"]
            for r in item["resources"]
            if " ".join(r["name"].lower().split()) == prefix
            and r["url"].lower().endswith("." + suffix)
            and r.get("format", "").lower() == suffix
        ]
        if len(choices) != 1:
            raise ValueError(
                f"Expected one resource for {prefix}, found {len(choices)}"
            )
        return choices[0]

    return {
        "names": find(f"naics descriptors {year}"),
        "revenue": find(f"total revenue {year} 30k 5m"),
        "expenses": find(f"total expenses value {year} 30k 5m"),
        "profits": find(f"profit non profit businesses {year} 30k 5m"),
        "dictionary": find("data dictionary", "txt"),
    }


def number(value, factor=1):
    if value.strip() in MISSING:
        return None
    result = float(value) * factor
    if not math.isfinite(result):
        raise ValueError("Nonfinite benchmark")
    return round(result) if factor == 1000 else result


def dataset(path, headers, year):
    # The publisher CSVs contain bilingual quoted headings with embedded newlines.
    raw = path.read_bytes()
    try:
        raw.decode("utf-8-sig")
        codec = "utf-8-sig"
    except UnicodeDecodeError:
        codec = "cp1252"
    with path.open(encoding=codec, newline="") as handle:
        reader = csv.reader(handle, strict=True)
        head = [" ".join(c.casefold().replace("_", " ").split()) for c in next(reader, [])]
        for index, prefix in headers:
            if index >= len(head) or not head[index].startswith(prefix):
                raise ValueError(
                    f"{path.name}: changed field at column {index}, expected {prefix}"
                )
        for row in reader:
            if not row or not any(v.strip() for v in row):
                continue
            # In ISED 2024 one incorporated record splits after its status.
            # Only this exact continuation is known. It is outside status 3.
            if year == 2024 and path.name == "expenses" and row == ["2"]:
                row = next(reader, [])
                if row[:3] != ["", "411190", "00"] or row[-1] != "2024":
                    raise ValueError("expenses: malformed split record")
                row[0] = "2"
            if len(row) != len(head):
                raise ValueError(f"{path.name}: truncated or malformed CSV row")
            if row[-1] == str(year):
                yield row
            elif path.name != "names":
                raise ValueError(f"{path.name}: unexpected year at line {reader.line_num}")


def eligible(rows):
    for row in rows:
        if row[0] not in {"1", "2", "3"}:
            raise ValueError("Unexpected ISED incorporation status")
        if row[0] == "3":
            if row[2] not in GEO:
                raise ValueError("Unknown ISED geography " + row[2])
            code = RANGES.get(row[1], row[1])
            if not re.fullmatch(r"\d{2,6}|\d{2}-\d{2}", code):
                raise ValueError("Unexpected NAICS code")
            yield code, row[2], row


QUARTILES = ("bottom quartile", "lower middle", "upper middle", "top quartile")


def revenue_edges(fields):
    # ISED repeats each interior cutoff in both adjacent groups. A missing
    # cutoff remains missing, even if the published group mean is available.
    pairs = [number(x, 1000) for x in fields]
    if len(pairs) != 8 or pairs[1:7:2] != pairs[2:8:2]:
        raise ValueError("Inconsistent revenue group limits")
    edges = [*pairs[::2], pairs[-1]]
    known = [x for x in edges if x is not None]
    if known != sorted(known) or any(x < 30000 or x > 5000000 for x in known):
        raise ValueError("Unexpected revenue group limits")
    return edges


def joined_rows(rows, source, seen, expected=None):
    """Reconcile *all* combined-status keys, including suppressed observations."""
    for code, geo, row in eligible(rows):
        key = code, geo
        if key in seen:
            raise ValueError(f"{source}: repeated NAICS {code}, area {geo}")
        if expected is not None and key not in expected:
            raise ValueError(f"{source}: no matching revenue key for {code}, area {geo}")
        seen.add(key)
        yield code, geo, row
    if expected is not None and seen != expected:
        code, geo = min(expected - seen)
        raise ValueError(f"{source}: {len(expected - seen)} missing keys, including {code}, area {geo}")


def group_means(row):
    """Independently published subgroup means. Never solve for suppressed cells."""
    result = []
    for index, sign in ((16, 1), (34, -1)):
        value = number(row[index], 1000)
        grade = row[index + 1]
        if value is None:
            result.append(None)
        elif value * sign < 0 or grade not in {"A", "B", "C", "D", "E"}:
            raise ValueError("Unexpected subgroup net amount or quality indicator")
        else:
            result.append([value, grade])
    return result


def collect(files, year):
    names = {}
    for row in dataset(files["names"], [(0, "naics code"), (1, "description english"), (3, "year")], year):
        if row[0] in names or not row[1].strip():
            raise ValueError(f"Invalid or duplicate NAICS descriptor for {row[0]}")
        names[row[0]] = row[1].strip()

    # Prevent a change in the geography or incorporation status columns from
    # silently changing which series are joined across files.
    keys = [(0, "incorporation status"), (1, "naics code")]
    revenue_keys = set()

    def table(source, geo, headers):
        rows = dataset(files[source], [*keys, (2, geo), *headers], year)
        if source == "revenue":
            return joined_rows(rows, source, revenue_keys)
        return joined_rows(rows, source, set(), revenue_keys)

    rev_header = [
        (3, "whole industry"),
        (4, "whole industry low revenue"),
        (14, "whole industry total revenue"),
        (15, "quality indicator"),
        *((6 + 2*i + j, f"{label} {end} revenue range")
          for i, label in enumerate(QUARTILES) for j, end in enumerate(("low", "high"))),
        *((16 + i, f"{label} total revenue") for i, label in enumerate(QUARTILES)),
        (34, "year"),
    ]
    industries = {}
    for code, geo, row in table("revenue", "province", rev_header):
        n, revenue = number(row[3]), number(row[14], 1000)
        if n is None and revenue is None:
            continue
        if n is None or not n.is_integer() or n <= 0 or revenue is None or not 30000 <= revenue <= 5000000:
            raise ValueError(f"Invalid revenue or business count for {code}, area {geo}")
        if row[4:6] != ["30", "5000"]:
            raise ValueError("Unexpected cohort revenue band")
        profile = industries.setdefault(code, {"name": names[code], "areas": {}})
        profile["areas"][geo] = {
            "n": int(n),
            "mean": [revenue],
            "q": [row[15]],
            "quartiles": [number(x, 1000) for x in row[16:20]],
            "revenue_edges": revenue_edges(row[6:14]),
        }
    ex_header = (
        [(136, "year")]
        + [(131 + i, f"{label} net profit/loss") for i, label in enumerate(QUARTILES)]
        + [(idx, name) for idx, name in COSTS]
        + [(idx + 1, "quality indicator") for idx, _ in COSTS]
    )
    for code, geo, row in table("expenses", "province", ex_header):
        target = industries.get(code, {}).get("areas", {}).get(geo)
        if target is not None:
            target["quartile_profits"] = [number(x, 1000) for x in row[131:135]]
            for i, _ in COSTS:
                value = number(row[i], 1000)
                target["mean"].append(value)
                target["q"].append(row[i + 1] if value is not None else "")
    outcome_fields = [
        (3, "% of profitable"), (16, "profitable net profit"), (17, "quality indicator"),
        (34, "non-profitable net loss"), (35, "quality indicator"), (40, "year"),
    ]
    for code, geo, row in table("profits", "canada provinces", outcome_fields):
        target = industries.get(code, {}).get("areas", {}).get(geo)
        if target is not None:
            share = number(row[3])
            if share is not None and not 0 <= share <= 100:
                raise ValueError("Unexpected profitable business share")
            target["profitable"] = share
            target["group_means"] = group_means(row)
    profiles = []
    duplicates = {}
    for code, item in sorted(industries.items(), key=lambda t: (len(t[0]), t[0])):
        if "00" not in item["areas"]:
            continue
        for cohort in item["areas"].values():
            if (
                len(cohort["mean"]) != 6
                or "profitable" not in cohort
                or any(q not in {"", "A", "B", "C", "D", "E"} for q in cohort["q"])
            ):
                raise ValueError(f"Incomplete financial data for {code}")
        signature = (item["name"], json.dumps(item["areas"], sort_keys=True))
        if signature in duplicates:
            duplicates[signature]["aliases"].append(code)
        else:
            profile = {
                "code": code,
                "aliases": [],
                "name": item["name"],
                "areas": item["areas"],
            }
            profiles.append(profile)
            duplicates[signature] = profile
    print(f"{len(revenue_keys):,} distinct combined-status NAICS and geography pairs matched in all three ISED files")
    return profiles


def install(folder, profiles, meta, target):
    grouped = {}
    for p in profiles:
        grouped.setdefault(p["code"][:2], []).append(p)
    shards = []
    new = folder / "edition"
    new.mkdir()
    for group, rows in sorted(grouped.items()):
        name = group + ".json.gz"
        shards.append(name)
        raw = json.dumps(
            rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
        (new / name).write_bytes(gzip.compress(raw, mtime=0))
    meta.update(shards=shards, industry_count=len(profiles))
    (new / "edition.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
    )
    target.mkdir(parents=True, exist_ok=True)
    # Collection runs inside an isolated workflow checkout. An unsuccessful validation
    # cannot generate a Pages dispatch or commit a partial public edition.
    for p in new.iterdir():
        p.replace(target / p.name)
    for p in target.glob("*.json.gz"):
        if p.name not in shards:
            p.unlink()


def published_coverage(profiles):
    return {(code, area) for p in profiles for code in (p["code"], *p["aliases"]) for area in p["areas"]}


def check_previous(target, profiles):
    """Same-year corrections may merge or split aliases. Check their underlying keys."""
    old = json.loads((target / "edition.json").read_text())
    prior = set()
    for name in old["shards"]:
        if not re.fullmatch(r"\d{2}\.json\.gz", name):
            raise ValueError("Invalid prior edition shard")
        prior.update(published_coverage(json.loads(gzip.decompress((target / name).read_bytes()))))
    missing = prior - published_coverage(profiles)
    if missing:
        code, area = min(missing)
        raise ValueError(f"Review {len(missing)} lost same-year benchmarks including {code}, area {area}")


def main():
    with tempfile.TemporaryDirectory(dir=ROOT / "data") as work:
        folder = Path(work)
        fetch(SEARCH, folder / "catalog", 16 * 1024 * 1024)
        content = json.loads((folder / "catalog").read_text())
        year, item = discover(content["result"]["results"])
        urls = urls_for(item, year)
        files = {}
        for key in ["names", "revenue", "expenses", "profits"]:
            files[key] = folder / key
            fetch(urls[key], files[key], 90 * 1024 * 1024)
        profiles = collect(files, year)
        if len(profiles) < 100:
            raise ValueError("Incomplete national edition")
        target = ROOT / "data" / str(year)
        old = ROOT / "data/current.json"
        if old.exists() and json.loads(old.read_text())["year"] > year:
            raise ValueError("Publisher would roll back to an older edition")
        if (target / "edition.json").exists() and len(profiles) < 0.8 * json.loads(
            (target / "edition.json").read_text()
        )["industry_count"]:
            raise ValueError("Review the material coverage change before publication")
        if (target / "edition.json").exists():
            check_previous(target, profiles)
        meta = {
            "year": year,
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "https://open.canada.ca/data/en/dataset/" + item["id"],
            "resources": urls,
        }
        # Reuse the verified files for the per-quartile rent history.
        if __package__:
            from . import rent_history
        else:
            import rent_history
        rent_history.save(files, meta)
        install(folder, profiles, meta, target)
        pending = old.with_suffix(".tmp")
        pending.write_text(json.dumps({"year": year}) + "\n")
        pending.replace(old)
        print(f"Validated {len(profiles):,} profiles in the {year} edition")


if __name__ == "__main__":
    main()
