"""Rebuild the reviewed editions from saved publisher HTML. Requires Beautiful Soup."""

import json, re, sys
from pathlib import Path
from bs4 import BeautifulSoup

DIR = Path(sys.argv[1])
out = {}


def tables(file):
    return BeautifulSoup(
        (DIR / file).read_bytes().decode("utf8"), "html.parser"
    ).select("table")


def cells(t):
    return [
        [" ".join(c.get_text(" ", strip=True).split()) for c in r.select("th,td")]
        for r in t.select("tr")
    ]


for year in range(2022, 2026):
    url = (
        "https://ised-isde.canada.ca/site/sme-research-statistics/en/key-small-business-statistics/key-small-business-statistics-"
        + str(year)
    )
    groups = []
    for t in tables("ised" + str(year)[2:]):
        if "survival rate" not in t.get_text(" ", strip=True)[:70].lower():
            continue
        i = len(groups)
        names = [
            ["Canada", "Goods-producing", "Services-producing"],
            ["1–4 employees", "5–19 employees", "20–99 employees"],
            ["Majority male-owned", "Majority female-owned", "Equally owned"],
        ][i]
        rows = cells(t)
        print(year, rows[0], rows[1])
        v = [
            r
            for r in rows[1:]
            if len(r) == 4 and re.search(r"\d", r[0]) and "%" in r[1]
        ]
        assert [int(re.search(r"\d+", r[0])[0]) for r in v] == list(
            range(len(v))
        ) and len(v) > 10
        series = {
            n: [float(r[j + 1].rstrip("%")) for r in v] for j, n in enumerate(names)
        }
        groups.append(
            dict(
                label=["Sector", "Starting workforce", "Ownership"][i],
                source=url + "#" + t.find_previous(id=True)["id"],
                series=series,
            )
        )
    assert len(groups) == 3
    out[str(year)] = groups
ind = {}
for r in cells(tables("industry")[0]):
    if r and r[0] in ("Spread", "Average", "Standard deviation"):
        continue
    if r:
        r[0] = r[0].replace("Administative", "Administrative")
    if len(r) == 8 and re.fullmatch(r"0\.\d+", r[1]):
        ind[r[0]] = [100] + [round(float(x) * 100, 2) for x in r[1:]]
assert len(ind) > 12
out["2002 entrants"] = [
    dict(
        label="Industry",
        source="https://www150.statcan.gc.ca/n1/pub/11-622-m/2012028/t002-eng.htm",
        series=ind,
    )
]
for groups in out.values():
    for g in groups:
        for v in g["series"].values():
            assert v[0] == 100 and all(0 <= x <= 100 for x in v)
(Path(__file__).resolve().parents[1] / "web/data/survival.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2) + "\n"
)
