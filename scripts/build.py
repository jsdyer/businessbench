#!/usr/bin/env python3
"""Publish financial profiles and the private comparison calculator from a saved ISED edition."""

import rent
from books import books
import industries
from collections import Counter, defaultdict
import csv
import gzip
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode
import re
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from collectors.ised import GEO
from history import mask_profile_bands, prepare
from search_metadata import add_search_metadata
from fees import comparison as fee_comparison
from citation import citation
from chart import chart_data, location_chart, revenue_chart

BASE = "https://coolcode.ca/businessbench/"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
NUMERIC = re.compile(r"\d{2,6}|\d{2}-\d{2}")
LABELS = (
    "Revenue",
    "Total expenses",
    "Net profit or loss",
    "Cost of sales",
    "Operating expenses",
    "Rent",
)
QUALITY = "A excellent · B very good · C good · D acceptable · E use with caution. Grades describe the extent of imputation in the published estimate."


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def write(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value, encoding="utf-8")


def enc(value):
    return (
        json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def a(href, name):
    return f'<a href="{escape(href, quote=True)}">{escape(name)}</a>'


def money(value):
    return f"${value:,.0f}" if value is not None else "Unavailable"


def pct(value):
    return f"{value:.1f}%" if value is not None else "Unavailable"


def margin(cohort):
    revenue, _, profit, *_ = cohort["mean"]
    return 100 * profit / revenue if revenue and profit is not None else None


def read_data(root):
    year = read(root / "data/current.json")["year"]
    folder = root / "data" / str(year)
    meta = read(folder / "edition.json")
    profiles = {}
    if meta["year"] != year:
        raise ValueError("Source edition mismatch")
    for name in meta["shards"]:
        if not re.fullmatch(r"\d{2}\.json\.gz", name):
            raise ValueError("Invalid data shard")
        for row in json.loads(gzip.decompress((folder / name).read_bytes())):
            code = row["code"]
            if (
                code in profiles
                or not NUMERIC.fullmatch(code)
                or "00" not in row["areas"]
            ):
                raise ValueError("Invalid or duplicate national profile")
            profiles[code] = row
    if len(profiles) != meta["industry_count"] or not profiles:
        raise ValueError("Saved coverage mismatch")
    return profiles, meta


def highlights(profiles, year):
    cards = []
    for code, area, title in (
        ("722511", "00", "Full-service restaurants"),
        ("4571", "00", "Gas stations"),
        ("5415", "12", "Computer systems design in Nova Scotia"),
    ):
        row = profiles.get(code, {}).get("areas", {}).get(area)
        if not row or margin(row) is None:
            continue
        revenue, _, profit, *_ = row["mean"]
        result = "loss" if profit < 0 else "profit"
        if area == "12":
            if row["profitable"] is None:
                continue
            text = (f'{pct(row["profitable"])} of {row["n"]:,} businesses made a profit. '
                    f'The average across all of them was a {money(abs(profit))} {result}.')
        else:
            text = (f'Average revenue was {money(revenue)}. That works out to '
                    f'${abs(margin(row)):.2f} in net {result} per $100 of revenue.')
            if code == "722511" and row["mean"][5] is not None:
                text += f' Average rent was {money(row["mean"][5])}.'
        if "E" in [row["q"][i] for i in ([0, 2, 5] if code == "722511" else [0, 2])]:
            text += " Use caution with the grade E estimate."
        href = f'./records/{code}/?area={area}#financial-profile'
        cards.append(f'<a href="{href}"><strong>{title} →</strong>{text}</a>')
    if not cards:
        return ""
    return (f'<section id="highlights" class="highlights"><h2>What does $100 in sales leave over?</h2>'
            f'<p>{year} · Canada unless a province is named. These businesses earned $30,000 to $5 million '
            f'in annual revenue. The margin divides average net profit by average revenue.</p>'
            f'<div class="highlight-grid">{"".join(cards)}</div>'
            '<p>A majority can earn a profit while the average is negative. Each business counts once in the '
            'percentage, but a large loss can outweigh several small profits. Open a profile for grades and regional comparisons.</p></section>')


def comparison_header(prefix, year, profiles, shortcuts, *, home=False):
    # Keep the finder in the same position when the selected industry changes.
    tag = "h1" if home else "p"
    picks = "".join(
        f'<a data-code-link="{code}" href="{prefix}records/{code}/">{escape(label)}</a>'
        for code, label in shortcuts.items() if code in profiles
    )
    return f"""<div class="hero">
<div class="intro"><p class="eyebrow">Canadian benchmarks · {year}</p>
<{tag} class="comparison-prompt">How much do businesses <em>keep?</em></{tag}>
<p class="lead">Explore Canadian business profits by industry and region. {('<a class="books-jump" href="#books">Try the music publisher puzzle ↓</a>' if home else 'Compare your own figures privately.')}</p></div>
<img class="machine" src="{prefix}adding-machine.webp" alt="" fetchpriority="high">
<div class="find">
<div class="interactive lookup">
<label class="visually-hidden" for="industry-find">Find your industry</label>
<div class="search-line">
<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
<input id="industry-find" type="search" autocomplete="off" aria-controls="industry-matches" aria-describedby="find-status" placeholder="Industry name or NAICS code">
<button id="industry-go" type="button" aria-label="Search and open the first matching industry">Search <span aria-hidden="true">→</span></button></div>
<div class="results"><span id="find-status" role="status"></span>
<ul class="pick-list" id="industry-matches"></ul></div></div>
<div class="shortcuts">{picks}
<a class="all-industries" aria-label="Browse all industries · {len(profiles):,} profiles" href="{prefix}records/">Browse all {len(profiles):,} <span aria-hidden="true">→</span></a></div></div></div>"""


def sources(meta, profile, prefix):
    r = meta["resources"]
    return (
        '<section class="sources" id="sources"><h2>Sources and coverage</h2><p>Financial Performance Data is prepared from Canadian business tax records. '
        "This edition combines incorporated and unincorporated businesses with $30,000 to $5 million in annual revenue. "
        "All amounts are Canadian dollars. Publisher amounts in thousands are converted to dollars.</p>"
        f"<p>Reference year <strong>{meta['year']}</strong> · Source files checked {escape(meta['checked_at'][:10])} UTC. "
        "The source is checked monthly. Withheld or missing values appear as unavailable. Method changes can affect comparisons between years.</p>"
        "<p>"
        + a(prefix + "data/benchmarks.csv", "Download benchmark figures (CSV)")
        + " · "
        + a(meta["source"], "ISED open-data edition")
        + " · "
        + a(r["revenue"], "Revenue CSV")
        + " · "
        + a(r["expenses"], "Expenses CSV")
        + " · "
        + a(r["profits"], "Profitable businesses CSV")
        + " · "
        + a(r["dictionary"], "ISED data dictionary")
        + "</p>"
        + "<p>"
        + a(
            "https://ised-isde.canada.ca/app/ixb/cis/performance/rev/"
            + profile["code"]
            + "?wbdisable=true",
            "ISED industry report",
        )
        + " · "
        + a(
            "https://open.canada.ca/en/open-government-licence-canada",
            "Open Government Licence – Canada",
        )
        + "</p></section>"
    )


def financial_citation(profile, meta):
    ca = profile["areas"]["00"]
    record = BASE + "records/" + profile["code"] + "/"
    grade = ca["q"][0]
    quality = f" Revenue quality grade {grade}." if grade else ""
    if grade == "E":
        quality += " Use with caution."
    content = (
        f'Statistics Canada, Financial Performance Data, published by ISED, {meta["year"]}. '
        f'{escape(profile["name"])} (NAICS {profile["code"]}). '
        f'<span data-cite-area>Canada</span>, <span data-cite-count>{ca["n"]:,}</span> businesses with '
        f'$30,000 to $5 million in annual revenue. Mean annual revenue: '
        f'<span data-cite-revenue>{money(ca["mean"][0])}</span> CAD.'
        f'<span data-cite-quality>{escape(quality)}</span> Source: {escape(meta["source"])} '
        f'· Business Bench, CoolCode.ca: <span data-cite-link data-record="{record}">{record}</span>'
    )
    return citation(content, "financial benchmark", key="cite-benchmark")


def regional_margins(profile, year):
    areas = profile["areas"]
    if len(areas) == 1:
        return "<p>This edition has a Canadian benchmark only for this industry.</p>"
    values = {k: margin(row) for k, row in areas.items()}
    observed = [value for value in values.values() if value is not None]
    low, high = min([0, *observed]), max([0, *observed])
    span = high - low or 1
    zero = -100 * low / span
    rows = []
    for key, row in sorted(areas.items()):
        value = values[key]
        bar = ""
        if value is not None:
            offset = 100 * value / span
            bar = (f'<div class="margin-track" aria-hidden="true" style="--zero:{zero:.4f}%">'
                   f'<span class="{"loss" if value < 0 else "gain"}" '
                   f'style="left:{zero + min(offset, 0):.4f}%;width:{abs(offset):.4f}%"></span></div>')
        caution = ' <small>Use with caution (grade E).</small>' if "E" in (row["q"][0], row["q"][2]) else ""
        rows.append(
            f'<li><div><strong>{escape(GEO[key])}</strong> · {row["n"]:,} businesses'
            f'<br>Mean revenue {money(row["mean"][0])} · Mean net profit {money(row["mean"][2])}{caution}</div>'
            f'<div>Margin <strong>{pct(value)}</strong>{bar}</div>'
            f'<button type="button" class="interactive" data-region="{key}" '
            f'aria-label="View costs for {escape(GEO[key])}">View costs</button></li>'
        )
    return (f'<details id="regional-margins"><summary>Published regions for {escape(profile["name"])} · compare profit margins</summary>'
            f'<p>{year} · CAD · Annual revenue of $30,000 to $5 million. Each margin divides mean net profit by mean revenue. '
            'Bars share one scale. Losses extend left of zero. A missing figure stays unavailable.</p>'
            '<p>Combined regions overlap their provinces or territories. Avoid adding these counts together.</p>'
            f'<ul class="region-list">{"".join(rows)}</ul></details>')


def revenue_groups(profile, year):
    row = profile["areas"]["00"]
    edges = row["revenue_edges"]
    items = []
    for i, (label, sales, profit) in enumerate(zip(
        ("Lowest 25%", "Lower middle", "Upper middle", "Highest 25%"),
        row["quartiles"], row["quartile_profits"], strict=True
    )):
        low, high = edges[i:i + 2]
        limits = f"{money(low)}–{money(high)}" if None not in (low, high) else "Range unavailable"
        if i in row.get("withheld", []):
            limits += " · Mean outside range"
        ratio = 100 * profit / sales if sales and profit is not None else None
        net = "-" + money(-profit) if profit is not None and profit < 0 else money(profit)
        items.append(
            f'<li><div><small>{label}</small><strong data-limits>{limits}</strong>'
            '<span hidden data-match>Your revenue range</span></div>'
            f'<div><small>Mean revenue</small><strong data-quartile>{money(sales)}</strong></div>'
            f'<div><small>Mean net profit</small><strong data-group-profit>{net}</strong></div>'
            f'<div><small>Net margin</small><strong data-group-margin>{pct(ratio)}</strong>'
            '<div class="margin-track" aria-hidden="true" hidden><span></span></div></div></li>'
        )
    return f"""<section id="by-revenue" aria-labelledby="size-heading">
<p class="eyebrow">{year} · <span id="size-region">Canada</span> · NAICS {profile["code"]} · Annual CAD</p>
<h3 id="size-heading">How does profit vary by business size?</h3>
<p><b>{escape(profile["name"])}</b> · ISED groups these businesses by annual revenue. Each group contains about a quarter of the businesses.</p>
<p id="size-overall">Net margin for all sizes · <strong>{pct(margin(row))}</strong></p>
<p id="size-caution"{'' if 'E' in (row['q'][0], row['q'][2]) else ' hidden'}>Use caution. An industry-wide figure has grade E.</p>
<ul id="size-groups"{' hidden' if not any(x is not None for x in row["quartiles"] + row["quartile_profits"]) else ''}>{"".join(items)}</ul>
<p id="size-empty"{'' if all(x is None for x in row["quartiles"] + row["quartile_profits"]) else ' hidden'}>ISED has not published any group figures here.</p>
<p class="interactive" id="size-axis"></p>
<a class="interactive" id="size-canada" href="#by-revenue" hidden>See Canada instead</a>
<p class="size-method">Net margin divides each group’s mean net profit by its mean revenue. Ranges use thousand-dollar cutoffs. ISED gives no separate quality grades for these group figures. We withhold a group’s figures when mean revenue falls outside its range by more than $1,000.</p>
<p><a class="interactive" id="size-find" href="#revenue">Find my revenue range</a> <a href="#sources">Check the sources</a></p>
</section>"""


def location_links(config, profiles):
    """Link only reviewed four-digit groups across the two independently dated sources."""
    if not re.fullmatch(r"\d+", config["edition"]):
        raise ValueError("Invalid Main Street Census edition")
    combined = {"15": {"10","11","12","13"}, "49": {"46","47","48"}, "63": {"60","61","62"}}
    for area, pair in config["examples"].items():
        if area not in GEO or len(pair) != 2 or pair[0]["id"] == pair[1]["id"]:
            raise ValueError("Invalid Main Street regional example")
        for place in pair:
            if (not re.fullmatch(r"\d{7}", place["id"]) or not place["name"].strip()
                    or (area != "00" and place["id"][:2] not in combined.get(area, {area}))):
                raise ValueError("Invalid Main Street municipality")
    result = {}
    for code, profile in profiles.items():
        group = code[:4]
        if group not in config["groups"] or group not in profiles:
            continue
        label = config["groups"][group]
        if not re.fullmatch(r"\d{4}", group) or profiles[group]["name"] != label:
            continue  # The financial edition can change independently of the location table.
        links = {}
        for area in profile["areas"]:
            if area not in config["examples"]:
                continue
            left, right = config["examples"][area]
            params = urlencode(dict(edition=config["edition"], industry=group, a=left["id"], b=right["id"]))
            links[area] = {"url":"https://coolcode.ca/mainstreetcensus/?" + params + "#result",
                           "title":f'Compare {left["name"]} and {right["name"]}'}
        if "00" in links:
            scope = "Broader industry" if code != group else "Same industry"
            result[code] = {"choices":links, "period":config["period"], "scope":f"{scope} · NAICS {group} · {label}"}
    return result


def location_panel(places):
    if not places:
        return ""
    first = places["choices"]["00"]
    return f"""<aside id="local-counts" aria-labelledby="place-title">
<div><p class="eyebrow">Main Street Census · {escape(places["period"])}</p>
<h3 id="place-title">How common is this industry locally?</h3>
<p>{escape(places["scope"])}</p>
<small>Statistics Canada counts locations with employees across revenue sizes. One business may have multiple locations.</small></div>
<div><a id="place-link" rel="noreferrer" href="{escape(first["url"], quote=True)}">{escape(first["title"])}</a>
<small>Start with these two places or choose your own.</small></div></aside>"""


def survival_link(sector, series, prefix):
    """Use a national sector comparison only where the 2002 study has a matching series."""
    if not sector or sector == "Business sector" or sector not in series:
        return ""
    age = 5
    rate = series[sector][age]
    target = urlencode(dict(edition="2002 entrants", group=0, a=sector, b="Business sector", years=age))
    return (f'<a class="survival-link" href="{prefix}businesssurvival/#{escape(target)}">'
            f'{escape(sector)} · {rate:g}% of Canadian firms that started in 2002 '
            'were still operating after five years. Compare the broader sector →</a>')


def report(p, meta, featured=False, places=None, industry_name=None, jump="", survival=""):
    year = meta["year"]
    areas = p["areas"]
    ca = areas["00"]
    options = "".join(
        f'<option value="{key}">{escape(GEO[key])}</option>'
        for key in GEO
        if key in areas
    )
    labels = ",".join(p["aliases"])
    alias = f" Equivalent NAICS codes: {escape(labels)}." if labels else ""
    heading = "Example industry" if featured else "Selected industry"
    tag = "h2" if featured else "h1"
    extra_links = '<a id="places-jump" href="#local-counts">Local business counts</a>' if places else ""
    if len(areas) > 1:
        extra_links += a("#regional-margins", "Compare regional margins")
    if p["code"] in {"722511", "722512"}:
        extra_links += a("../7225/#restaurant-count", "Restaurant location counts")
    prefix = "./" if featured else "../../"
    if not featured:
        extra_links += f'<a id="outcome-jump" href="../../?books={p["code"]}.00.guess#books">Profitable businesses vs average profit</a>'
    observations = chart_data(areas)
    table_rows = "".join(
        f'<tr><th scope="row">{label}</th><td class="amount" data-money="{i}">{money(ca["mean"][i])}</td>'
        f'<td data-quality="{i}">{escape(ca["q"][i] or "—")}</td></tr>'
        for i, label in enumerate(LABELS)
    )
    return f"""<section class="report" id="financial-profile"><div class="report-top"><div><p class="eyebrow">{heading} · {year} · NAICS {p["code"]}</p>
<{tag} class="industry-name">{escape(industry_name or p["name"])}</{tag}><p id="cohort">{ca["n"]:,} businesses · Canada</p></div><div class="interactive"><label for="region">Benchmark region</label><select id="region">{options}</select></div></div>
<p hidden id="area-fallback" role="status"></p>
<div class="print-title">Business Bench · Canadian small business benchmarks</div>
<div class="kpis"><div class="kpi"><span>Average revenue</span><strong data-money="0">{money(ca["mean"][0])}</strong><small>Annual sales · CAD</small></div><div class="kpi"><span>Average expenses</span><strong data-money="1">{money(ca["mean"][1])}</strong><small>Annual costs · CAD</small></div><div class="kpi"><span>Net profit margin</span><strong id="headline-margin">{pct(margin(ca))}</strong><small>Net result <b data-money="2">{money(ca["mean"][2])}</b></small><small id="margin-warning"{'' if margin(ca) is not None and 'E' in (ca['q'][0], ca['q'][2]) else ' hidden'}>Use with caution · grade E</small></div><div class="kpi"><span>Profitable firms</span><strong id="profit-share">{pct(ca["profitable"])}</strong><small>Share reporting a profit</small></div></div>
<a id="national-jump" href="#national-comparison" hidden><span id="margin-gap"></span> <b>Compare with Canada ↓</b></a>
<div class="report-links">
<a class="interactive action" href="#compare">Compare my margin</a>
<a href="#revenue-chart">Follow $100<span> in sales</span></a>
<a class="interactive" href="#lease">Test a lease<span> by year</span></a>
<a href="#report-guide">More<span> in this report</span> ↓</a>
<button class="interactive" id="print-profile" type="button" title="Print the public benchmark without your private figures"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 9V3h12v6M6 17H2V9h20v8h-4M6 14h12v7H6zM17 11.5h2"/></svg>Print<span> benchmark</span></button>
</div>
<div class="columns">
<form class="compare interactive" id="compare" tabindex="-1"><p class="eyebrow">Private calculator · {year} · <span id="calc-place">Canada</span></p><h3>Compare your margin</h3>
<p id="calc-title">{escape(p["name"])}</p>
<p>Compare annual figures in CAD, then try a change in sales or costs. Your figures stay in this tab.</p>
<button type="button" id="try-example">Try an example<span> · $120,000 sales, $84,000 costs</span></button>
<p id="demo-label" hidden>Example amounts · Edit either figure to try your own.</p>
<div class="amounts"><div><label for="revenue">Revenue ($)</label><input id="revenue" type="text" autocomplete="off" inputmode="decimal" required maxlength="40" placeholder="e.g. $120,000.00">
</div><div><label for="expenses">Total expenses ($)</label><input id="expenses" type="text" autocomplete="off" inputmode="decimal" maxlength="40" placeholder="e.g. $84,000.00">
</div></div><p id="size-preview" hidden><span aria-live="polite"></span> <a href="#by-revenue">View ranges</a></p>
<details id="cost-inputs"><summary>Explain my margin gap · optional</summary>
<p>Enter either cost below to calculate the other from your total. You can also leave the total blank and enter both costs.</p>
<label for="cost-sales">Annual cost of sales ($)</label><input id="cost-sales" type="text" autocomplete="off" inputmode="decimal" maxlength="40" placeholder="e.g. 30,000">
<label for="operating">Annual operating expenses ($)</label><input id="operating" type="text" autocomplete="off" inputmode="decimal" maxlength="40" placeholder="e.g. 54,000">
<label for="rent-subtotal">Of that, rent ($) · optional</label><input id="rent-subtotal" type="text" autocomplete="off" inputmode="decimal" maxlength="40" placeholder="Included in operating expenses">
</details>
<div class="calculate"><button type="submit">Compare my margin</button><button type="reset" class="clear-figures">Clear my figures</button></div>
<output id="answer" for="revenue expenses cost-sales operating region" aria-live="polite" aria-atomic="true"></output>
<div id="annual-impact" role="group" aria-label="Annual net results at your revenue group’s margin" hidden></div>
<div id="scenario" hidden></div>
<div id="size-result" hidden><a href="#by-revenue">See all four revenue ranges</a></div>
<div id="margin-bars" role="group" aria-label="Net margins on the same scale" hidden></div>
<section id="cost-breakdown" aria-labelledby="cost-title" hidden>
<p class="eyebrow">{year} · NAICS {p["code"]} · CAD</p>
<h4 id="cost-title">What explains the gap with the whole industry?</h4>
<p id="cost-scope"></p>
<div id="cost-lines"></div>
<p id="cost-balance"></p>
<p id="cost-warning"></p>
<details><summary>How the gap adds up</summary>
<p>For each cost, subtract your cost per $100 from the benchmark’s. Add the two differences and the balance. Rent is already included in operating expenses.</p>
<p>The balance is $100 minus the benchmark’s cost of sales, operating expenses and net profit per $100. ISED rounds each estimate separately, which can leave a small difference.</p></details>
<p><a href="#annual-figures">Check benchmark figures and grades</a> · <a href="#sources">ISED sources</a></p>
</section></form>
<div class="public-figures">
{revenue_chart(p, year, observations)}
</div></div>
<div id="national-comparison" hidden aria-live="polite" aria-atomic="true">
<h3><span id="selected-name"></span> compared with Canada</h3>

<table><thead><tr><th scope="col">Measure</th><th scope="col">Selected region</th><th scope="col">Canada</th></tr></thead>
<tbody><tr><th scope="row">Mean revenue</th><td data-local="revenue"></td><td>{money(ca["mean"][0])}</td></tr>
<tr><th scope="row">Net margin</th><td data-local="margin"></td><td>{pct(margin(ca))}</td></tr>
<tr><th scope="row">Profitable businesses</th><td data-local="profitable"></td><td>{pct(ca["profitable"])}</td></tr></tbody></table>
<p>Canada includes this region. The gap uses unrounded margins. <a id="region-link">Link to this regional benchmark</a></p></div>
<nav id="report-guide" aria-label="More in this report">
<div><h3>Compare</h3><a id="compare-industries" href="{prefix}compare/?left={p["code"]}">Compare this industry with another</a>{extra_links}{jump}{survival}</div>
<div><h3>Costs and profit</h3><a href="#by-revenue">Profit by revenue range</a><a id="rent-link" href="{prefix}rent-and-profit/?code={p["code"]}">What if rent changes?</a><a id="past-rent" href="{prefix}rent-and-profit/?code={p["code"]}#rent-history">Compare break-even rent by year</a></div>
<div><h3>Reference</h3><a href="#annual-figures">Annual figures and grades</a><a href="#related-industries">Related industries</a><a href="#sources">Sources and coverage</a><a class="interactive" href="#industry-find">Change industry ↑</a></div>
</nav>
<details id="lease" class="interactive"><summary>Would this lease break even? Compare years</summary>
<p id="lease-loading" role="status"></p>
{rent.historical(inline=True)}
</details>
{location_panel(places)}
{revenue_groups(p, year)}
{financial_citation(p, meta)}
<p>Businesses in this profile reported <strong>$30,000 to $5 million</strong> in annual revenue.{alias}</p>
<div id="annual-figures"><h3>What did businesses report?</h3><table><thead><tr><th scope="col">Annual item</th><th scope="col">Mean CAD</th><th scope="col">Quality</th></tr></thead><tbody>{table_rows}</tbody></table>
<p class="line">Net profit as a share of revenue: <strong id="margin">{pct(margin(ca))}</strong>. This benchmark divides the published average profit by average revenue. Rent is already included in operating expenses.</p>
<details><summary>What the quality grades mean</summary><p>{QUALITY}</p></details></div>
<noscript><p>JavaScript enables the private calculator and region selector. The national figures and regional summary below are available to read.</p></noscript>

{regional_margins(p, year)}
<p class="return-links"><a href="#financial-profile">↑ Back to benchmark</a> <a class="interactive" href="#industry-find">Search industries</a></p>
<div class="print-source">Source · ISED Financial Performance Data, {year}. Annual revenue of $30,000 to $5 million, in Canadian dollars. Margins divide average net profit by average revenue. E indicates an estimate to use with caution. Figures are rounded.<br><span>{BASE}records/{p["code"]}/</span></div>
</section><script type="application/json" id="profile-data">{enc({"code":p["code"], "name":p["name"], "areas": areas, "geos": GEO, "flow": observations, "places": places["choices"] if places else {}})}</script>"""


def industry_tree(profiles):
    """Use the closest published NAICS prefix, including multi-sector ranges."""
    ranges = {}
    for key in profiles:
        if "-" in key:
            low, high = map(int, key.split("-"))
            ranges.update({str(n): key for n in range(low, high + 1)})
    parents, children = {}, defaultdict(list)
    for code in sorted(profiles):
        parent = next(
            (code[:n] for n in range(len(code) - 1, 1, -1) if code[:n] in profiles),
            ranges.get(code[:2]) if code.isdigit() else None,
        )
        parents[code] = parent
        children[parent].append(code)
    return parents, children


def browse(p, prefix, profiles, tree, examples=()):
    code = p["code"]
    parents, children = tree
    parent = parents[code]
    sections = []

    def group(heading, codes):
        links = [
            a(prefix + "records/" + k + "/", f'{profiles[k]["name"]} · NAICS {k}')
            for k in codes if k != code
        ]
        if links:
            sections.append(f'<h3>{heading}</h3><p class="tabs">{" ".join(links)}</p>')

    if parent:
        group("Broader benchmark", [parent])
    group("More specific industries", children.get(code, ()))
    if parent:
        peers = children[parent]
        index = peers.index(code)
        group("Other profiles in this group", peers[max(0, index - 1):index + 2])
    else:
        group("Other sectors", children[None])
    group("Example industries", examples)
    more = ""
    if code == "7225":
        more = (
            "<p>"
            + a(
                "https://coolcode.ca/mainstreetcensus/records/industry-7225/",
                "Restaurant locations with employees by community",
            )
            + " · "
            + a(
                "https://coolcode.ca/mainstreetcensus/records/langley-restaurant-locations/",
                "Compare restaurant locations in the two Langleys",
            )
            + "</p>"
        )
    return (
        '<section id="related-industries" class="topic-links"><h2>Explore the NAICS hierarchy</h2>'
        + "".join(sections)
        + more
        + "<p>"
        + a(
            "https://coolcode.ca/mainstreetcensus/",
            "Compare employer locations in Main Street Census",
        )
        + " · "
        + a("https://coolcode.ca/wagewindow/", "Look up Canadian occupational wages")
        + "</p></section>"
    )


def financial_intro(profile, meta, headline):
    ca = profile["areas"]["00"]
    year = meta["year"]
    name, code = profile["name"], profile["code"]
    revenue, profit = ca["mean"][0], ca["mean"][2]
    scope = "$30,000 to $5 million"
    heading = headline["title"] if headline else f"{name} financial benchmarks in Canada"
    cohort = f"{ca['n']:,} " + (headline["subject"].removeprefix("Canadian ") if headline else "businesses")
    lead = (f"ISED’s {year} Canadian benchmark covers {cohort} with annual revenue "
            f"of {scope}. Mean revenue was {money(revenue)}.")
    if profit is not None:
        measure = "net loss" if profit < 0 else "net profit"
        lead += f" Mean {measure} was {money(abs(profit))}."
    rate = margin(ca)
    if rate is not None:
        lead += f" That gives a national net margin of {pct(rate)}."
    caution = "E" in (ca["q"][0], ca["q"][2])
    if caution:
        lead += " ISED grades at least one of these estimates E. Use it with caution."
    title = f"{name} (NAICS {code}) · Canadian profit margins"
    result = "See revenue, expenses and available profit estimates."
    if rate is not None and not caution:
        result = f"Mean revenue was {money(revenue)}. Net margin was {pct(rate)}."
    elif revenue is not None and ca["q"][0] != "E":
        result = f"Mean revenue was {money(revenue)}. Check profit quality grades."
    regional = len(profile["areas"]) > 1
    coverage = "Compare margins by region." if regional else "Canada only."
    desc = (f"NAICS {code} in Canada, {year}. {ca['n']:,} businesses with {scope} in revenue. "
            f"{result} {coverage}")
    comparison = a("#financial-profile", "View the benchmark")
    actions = " · ".join((comparison,
                          a("#annual-figures", "Annual figures"),
                          a("#revenue-chart", "See costs per $100"), a("#sources", "Check the financial data")))
    if profile["code"] in {"722511", "722512"}:
        actions += " · " + a("../7225/#restaurant-count", "How many restaurant locations are there in Canada?")
    return title, desc, profile_header(profile, heading, lead) + f'<p class="subnav">{actions}</p></div>'


def profile_header(profile, title, lead):
    return (f'<div class="hgroup" id="industry-summary"><p class="eyebrow">{a("../", "Industry profiles")} / NAICS {profile["code"]}</p>'
            f'<h2>{escape(title)}</h2><p class="lead">{escape(lead)}</p>')


def restaurant_intro(profile, locations, profiles):
    period = locations["reference_period"]
    counts = locations["counts"]
    if set(counts) != {"7225", "722511", "722512"} or any(
        len(pair) != 2 or any(type(value) is not int or value < 0 for value in pair)
        for pair in counts.values()
    ):
        raise ValueError("Expected two national location counts for each restaurant industry.")
    if counts["7225"] != [a + b for a, b in zip(counts["722511"], counts["722512"])]:
        raise ValueError("Restaurant subindustries must reconcile to the published national count.")
    employees, without = counts["7225"]
    title = "How many restaurants are there in Canada?"
    lead = (f"Statistics Canada counted {employees:,} restaurant locations with employees in Canada in {period}. "
            "That count includes full-service restaurants and limited-service eating places.")
    desc = (f"In {period}, Canada had {employees:,} restaurant locations with employees. "
            "See the full-service and limited-service counts and the separate figures for locations without employees.")
    header = profile_header(profile, title, lead)
    table_links = []
    table_refs = []
    for key in ("with_employees", "without_employees"):
        table = locations["tables"][key]
        url = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=" + table.replace("-", "")
        table_links.append(a(url, "Table " + table))
        table_refs.append(f"Table {table}: {url}")
    quoted = (f"Statistics Canada, Canadian Business Counts, {period}. Canada had {employees:,} full-service and "
              f"limited-service restaurant locations with employees (NAICS 7225). A separate table counted {without:,} "
              "locations without employees. Each reporting location of a chain can count separately. "
              + " · ".join(table_refs) + " · Business Bench, CoolCode.ca: " + BASE + "records/7225/#restaurant-count")
    body = [header, f'<p>A separate table recorded {without:,} locations without employees. Each location of a chain can count separately. '
            'The register records locations by industry. Current opening status needs to be checked with the operator.</p>',
            location_chart(counts, period),
            citation(escape(quoted), "restaurant count", key="cite-restaurants"),
            '<table id="restaurant-count"><caption>Restaurant locations in Canada by service type, ' + escape(period) + '</caption>'
            '<thead><tr><th scope="col">Service type</th><th scope="col">With employees</th><th scope="col">Without employees</th></tr></thead><tbody>']
    for code, label in (("722511", "Full-service restaurants"), ("722512", "Limited-service eating places")):
        link = a("../" + code + "/", label) if code in profiles else label
        body.append(f'<tr><th scope="row">{link}</th><td>{counts[code][0]:,}</td><td>{counts[code][1]:,}</td></tr>')
    body.append(f'</tbody><tfoot><tr><th scope="row">Both types (NAICS 7225)</th><td>{employees:,}</td><td>{without:,}</td></tr></tfoot></table>')
    body.append('<p>Statistics Canada publishes both counts in its Canadian Business Counts tables. ' + " · ".join(table_links) + '.</p>')
    body.append('<p>' + a("https://coolcode.ca/mainstreetcensus/records/industry-7225/", "Explore restaurant locations with employees by community")
                + " · " + a("https://coolcode.ca/field-notes/counting-restaurant-locations-in-langley/", "How the two Langleys compare")
                + " · " + a("#financial-profile", "View financial benchmarks") + '</p></div>')
    return title, desc, "".join(body)


def build_survival(stage):
    """Run the archived edition's builder in isolation, then give all pages their final URLs."""
    source = ROOT / "merged" / "businesssurvival"
    subprocess.run([sys.executable, "scripts/build.py"], cwd=source, check=True)
    target = stage / "businesssurvival"
    shutil.copytree(source / "dist", target, ignore=shutil.ignore_patterns(".nojekyll"))
    for page in sorted(target.rglob("*.html")):
        text = page.read_text(encoding="utf-8")
        text = text.replace("https://coolcode.ca/businesssurvival/", BASE + "businesssurvival/")
        text = text.replace("https://github.com/jsdyer/businesssurvival", "https://github.com/jsdyer/businessbench/tree/main/merged/businesssurvival")
        text = text.replace("/report/?tool=businesssurvival", "/report/?tool=businessbench")
        page.write_text(text, encoding="utf-8")
        yield page.relative_to(stage).as_posix().removesuffix("index.html")


def build(root=ROOT):
    root = Path(root)
    profiles, meta = read_data(root)
    places = location_links(read(root / "config/main-street.json"), profiles)
    tool = read(root / "tool.json")
    tpl = (root / "web/index.html").read_text()
    config = read(root / "config/profiles.json")
    feature = config["featured"]
    examples = config["explore"]
    shortcuts = config["finder_shortcuts"]
    tree = industry_tree(profiles)
    name_counts = Counter(p["name"].casefold() for p in profiles.values())
    if feature not in profiles or any(k not in profiles for k in examples):
        raise ValueError("Select current NAICS profile codes in config/profiles.json")
    dest = root / "dist"
    with tempfile.TemporaryDirectory(dir=root) as wk:
        stage = Path(wk) / "site"
        shutil.copytree(root / "web", stage)

        def save(path, title, desc, body):
            prefix = "../" * path.count("/") or "./"
            tags = ""
            if path:
                url = BASE + path
                tags = (
                    f'<link rel="canonical" href="{url}"><meta property="og:type" content="website"><meta property="og:title" content="{escape(title, quote=True)}">'
                    f'<meta property="og:description" content="{escape(desc, quote=True)}"><meta property="og:url" content="{url}">'
                )
            sheets = {"records/": ["directory"], "compare/": ["pair"],
                      "rent-and-profit/": ["lease"], "fees.html": []}.get(path, ["scenario", "lease"])
            if not path:
                sheets = [*sheets, "books"]
            styles = "".join(f'<link rel="stylesheet" href="{prefix}{sheet}.css">' for sheet in sheets)
            if path == "rent-and-profit/":
                styles = styles.replace("lease.css", "lease.css?v=annual")
            out = (
                tpl.replace("{{STYLES}}", styles)
                .replace("{{TITLE}}", escape(title))
                .replace("{{DESCRIPTION}}", escape(desc, quote=True))
                .replace("{{ROOT}}", prefix)
                .replace("{{BODY}}", body)
                .replace("{{META}}", tags)
            )
            if not path:
                dataset = {
                    "@type": "Dataset",
                    "@id": BASE + "#ised",
                    "name": f"ISED Canadian small-business financial benchmarks, {meta['year']}",
                    "description": (
                        f"Mean revenue, expenses and net profit by Canadian industry and published region in {meta['year']}. "
                        "The figures combine incorporated and unincorporated businesses with annual revenue "
                        "of $30,000 to $5 million CAD."
                    ),
                    "distribution": {
                        "@type": "DataDownload", "encodingFormat": "text/csv",
                        "contentUrl": BASE + "data/benchmarks.csv",
                    },
                    "creator": {"@type": "Organization", "name": "Statistics Canada", "url": "https://www.statcan.gc.ca/"},
                    "publisher": {"@type": "Organization", "name": "Innovation, Science and Economic Development Canada"},
                    "isBasedOn": meta["source"],
                    "temporalCoverage": str(meta["year"]),
                    "license": "https://open.canada.ca/en/open-government-licence-canada",
                }
                out = add_search_metadata(
                    out, tool, category="BusinessApplication", datasets=[dataset]
                )
            dest_page = stage / path if path.endswith(".html") else stage / path / "index.html"
            write(dest_page, out)

        save(
            "fees.html", "Compare business incorporation fees in Canada",
            "Compare federal, BC, Ontario and Nova Scotia filing fees for an ordinary numbered or named company, with links to the official registries.",
            fee_comparison(read(root / "config/incorporation-fees.json")),
        )
        editions, archive = prepare(root, profiles, meta, places)
        withheld = mask_profile_bands(profiles)
        if withheld != editions[0]['profile_bands_withheld']:
            raise ValueError('Historical and profile exclusions disagree')
        write(stage / 'data/compare.json', enc(industries.compact(profiles, GEO)))
        save('compare/', industries.TITLE, industries.DESCRIPTION,
             industries.page(profiles, meta, config['comparisons']))
        write(stage / 'data/rent-editions.json', enc(editions))
        write(stage / 'data/rent.json', enc(dict(rent.compact(profiles, GEO), editions=editions)))
        for sector, rows in archive.items():
            write(stage / f'data/rent-history/{sector}.json', enc(rows))
        save('rent-and-profit/', rent.TITLE, rent.DESCRIPTION,
             rent.page(profiles, meta, read(root / 'config/rent-examples.json')))
        series = read(root / "merged/businesssurvival/web/data/survival.json")["2002 entrants"][0]["series"]

        def related_survival(code, prefix):
            sector = archive.get(code[:2], {}).get(code, {}).get("sector")
            return survival_link(sector, series, prefix)

        selected = profiles[feature]
        picks = highlights(profiles, meta["year"])
        hero = comparison_header("./", meta["year"], profiles, shortcuts, home=True)
        save(
            "",
            "Compare Canadian Small Business Financial Benchmarks by Industry",
            tool["description"],
            hero
            + report(selected, meta, featured=True, places=places.get(feature),
                     survival=related_survival(feature, "./"),
                     jump='<a href="#highlights">Industry highlights</a>' if picks else "")
            + '<p class="line">'
            + a(
                "records/" + feature + "/",
                f"Open the {selected['name'].lower()} profile",
            )
            + "</p>"
            + '<p class="line"><a href="./businesssurvival/">How many Canadian businesses stay open for 10 years?</a> '
            'Compare starting sizes and sectors. Staying open and making a profit are different outcomes.</p>'
            + books(stage, profiles, meta, config["books"], GEO)
            + picks
            + browse(selected, "./", profiles, tree, examples)
            + sources(meta, selected, "./"),
        )
        items = sorted(
            profiles.values(), key=lambda p: (p["name"].casefold(), p["code"])
        )
        listing = [dict(name=p["name"], code=p["code"], aliases=p["aliases"], areas=list(p["areas"])) for p in items]
        write(stage / "data/industries.json", enc(listing) + "\n")
        status = {k: meta[k] for k in ("year", "checked_at", "industry_count")}
        status["rent_history"] = editions
        status["regional_cohorts"] = sum(len(p["areas"]) for p in items)
        status["cohorts_by_area"] = {
            area: sum(area in p["areas"] for p in items) for area in GEO
        }
        write(stage / "data/status.json", json.dumps(status, indent=2) + "\n")
        with (stage / "data/benchmarks.csv").open(
            "w", encoding="utf-8", newline=""
        ) as f:
            writer = csv.writer(f)
            names = [
                "revenue",
                "expenses",
                "profit",
                "cost_of_sales",
                "operating_expenses",
                "rent",
            ]
            columns = [
                label + suffix for label in names for suffix in ("_cad", "_quality")
            ]
            writer.writerow(
                [
                    "reference_year",
                    "naics",
                    "industry",
                    "geography",
                    "businesses",
                    "profitable_percent",
                    *columns,
                    "bottom_quartile_mean_revenue_cad",
                    "lower_middle_quartile_mean_revenue_cad",
                    "upper_middle_quartile_mean_revenue_cad",
                    "top_quartile_mean_revenue_cad",
                    "minimum_revenue_cad", "revenue_25th_cutoff_cad", "revenue_median_cutoff_cad",
                    "revenue_75th_cutoff_cad", "maximum_revenue_cad",
                    "bottom_quartile_mean_profit_cad", "lower_middle_quartile_mean_profit_cad",
                    "upper_middle_quartile_mean_profit_cad", "top_quartile_mean_profit_cad",
                    "profitable_group_mean_cad", "profitable_group_grade",
                    "non_profitable_group_mean_cad", "non_profitable_group_grade",
                ]
            )
            for p in items:
                for geo, row in sorted(p["areas"].items()):
                    indicators = [
                        v for pair in zip(row["mean"], row["q"]) for v in pair
                    ]
                    writer.writerow(
                        [
                            meta["year"],
                            p["code"],
                            p["name"],
                            GEO[geo],
                            row["n"],
                            row["profitable"],
                            *indicators,
                            *row["quartiles"],
                            *row["revenue_edges"],
                            *row["quartile_profits"],
                            *(value for group in row.get("group_means", [None, None])
                              for value in (group or [None, None])),
                        ]
                    )
        restaurant_counts = read(root / "data/restaurant-locations.json")
        links = []
        for p in items:
            code = p["code"]
            nam = p["name"]
            label = f"{nam} (NAICS {code})" if name_counts[nam.casefold()] > 1 else nam
            count = p["areas"]["00"]["n"]
            if code == "7225":
                title, desc, intro = restaurant_intro(p, restaurant_counts, profiles)
                jump = '<a class="highlight-jump" href="#industry-summary">Restaurant counts and sources ↓</a>'
            else:
                title, desc, intro = financial_intro(p, meta, config["financial_headlines"].get(code))
                jump = '<a class="highlight-jump" href="#industry-summary">Canadian industry summary ↓</a>'
            save(
                "records/" + code + "/",
                title,
                desc,
                comparison_header("../../", meta["year"], profiles, shortcuts)
                + report(p, meta, places=places.get(code), industry_name=label, jump=jump,
                         survival=related_survival(code, "../../"))
                + intro
                + browse(p, "../../", profiles, tree)
                + sources(meta, p, "../../"),
            )
            search = (nam + " " + code + " " + " ".join(p["aliases"])).casefold()
            links.append(
                f'<li data-search="{escape(search, quote=True)}" data-code="{code}" '
                f'data-areas="{escape(enc({k: v["n"] for k, v in p["areas"].items()}), quote=True)}">'
                + a("./" + code + "/", label)
                + f"<small>NAICS {code} · {count:,} businesses</small></li>"
            )
        total = len(items)
        index = (
            f'<p class="eyebrow">ISED · {meta["year"]} financial data</p><h1>Industry financial profiles</h1><p class="lead">Browse {total:,} Canadian industry profiles. Open a report to see its cohort, costs and available provincial benchmarks.</p>'
            '<div class="filters interactive"><label for="directory-filter">Find an industry or NAICS code</label><input type="search" id="directory-filter" placeholder="Try photography or 54192">'
            f'<p id="directory-count" role="status">{total:,} profiles</p></div><ul class="directory">'
            + "".join(links)
            + f'</ul><script type="application/json" id="directory-geos">{enc(GEO)}</script>'
            '<script type="module" src="../directory.mjs"></script>'
        )
        save(
            "records/",
            "Canadian small-business financial profiles by industry",
            f"Explore {total:,} published industry profiles in ISED’s {meta['year']} Canadian small-business financial performance edition.",
            index,
        )
        survival_pages = list(build_survival(stage))
        sitemap = ET.Element(
            "urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        )
        for path in [
            "",
            "fees.html",
            "compare/",
            "rent-and-profit/",
            "records/",
            *survival_pages,
            *["records/" + code + "/" for code in sorted(profiles)],
        ]:
            ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = BASE + path
        (stage / "sitemap.xml").write_bytes(
            ET.tostring(sitemap, encoding="utf-8", xml_declaration=True)
        )
        (stage / ".nojekyll").touch()
        if dest.exists():
            shutil.rmtree(dest)
        stage.rename(dest)
        print(f"Built {total:,} financial profiles and {len(sitemap):,} sitemap URLs")


if __name__ == "__main__":
    build()
