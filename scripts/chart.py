"""Prepare the same per-$100 observations for the static chart and its region selector."""
from html import escape
from math import ceil, floor

MEASURES = ((3, "Cost of sales"), (4, "Operating expenses"), (2, "Net profit or loss"))


def dollars(value):
    if value is None:
        return "Unavailable"
    return ("−" if value < 0 else "") + f"${abs(value):,.2f}"


def values(row):
    revenue = row["mean"][0]
    return [
        round(100 * row["mean"][index] / revenue, 2)
        if revenue and row["mean"][index] is not None else None
        for index, _ in MEASURES
    ]


def chart_data(areas):
    national = values(areas["00"])
    result = {}
    for area, cohort in areas.items():
        amounts = values(cohort)
        observed = [value for value in amounts + national if value is not None]
        low = 10 * floor(min([0, *observed]) / 10)
        high = 10 * ceil(max([100, *observed]) / 10)
        result[area] = {"values": amounts, "low": low, "high": high}
    return result


def revenue_chart(profile, year, observations):
    item = observations["00"]
    low, high = item["low"], item["high"]
    span = high - low
    rows = []
    grades = profile["areas"]["00"]["q"]
    for i, (index, label) in enumerate(MEASURES):
        value = item["values"][i]
        delta = 100 * (value or 0) / span
        start = (100 * -low / span) + min(0, delta)
        caution = value is not None and "E" in (grades[0], grades[index])
        rows.append(f'''<li class="flow-row" data-flow-row="{i}" data-mean-index="{index}">
<div class="flow-read"><span>{label}</span><strong data-flow-value>{dollars(value)}</strong></div>
<div class="flow-track" aria-hidden="true"><i class="flow-bar" style="left:{start:.4f}%;width:{abs(delta):.4f}%"></i><i class="flow-reference" hidden></i></div>
<div class="flow-details"><span data-flow-baseline hidden></span><small data-flow-caution{'' if caution else ' hidden'}>Use with caution</small></div></li>''')
    return f'''<figure class="flow" id="revenue-chart" aria-labelledby="flow-title" style="--zero:{100 * -low / span:.4f}%">
<figcaption><p class="flow-scope"><span data-flow-region>Canada</span> · {year} · {escape(profile["name"])} <a class="interactive" href="#region">Change region</a></p><h3 id="flow-title">Where each $100 of revenue goes</h3></figcaption>
<div class="flow-axis" aria-hidden="true"><span data-flow-low>{dollars(low).replace(".00", "")}</span><span data-flow-high>{dollars(high).replace(".00", "")}</span></div>
<ol class="flow-rows">{"".join(rows)}</ol>
<p class="flow-key" id="flow-key" hidden><i aria-hidden="true"></i> Canada benchmark</p>
<p class="flow-note">Each amount divides the published mean by mean revenue for businesses earning $30,000 to $5 million. Rounded estimates can differ from $100 in total.</p>
</figure>'''


def location_chart(counts, period):
    rows = []
    for index, group in enumerate(("With employees", "Without employees")):
        full, limited = (counts[code][index] for code in ("722511", "722512"))
        total = counts["7225"][index]
        first = f"{full / total:.2%}" if total else "0%"
        second = f"{limited / total:.2%}" if total else "0%"
        rows.append(f'''<li><strong>{group}</strong> · {total:,} locations
<div class="location-track" aria-hidden="true"><i style="width:{first}"></i><i style="width:{second}"></i></div>
<p><b>{first}</b> full-service · <b>{second}</b> limited-service</p></li>''' if total else
                    f"<li><strong>{group}</strong> · 0 locations. Service-type shares are unavailable.</li>")
    return f'''<figure class="location-chart" aria-labelledby="location-chart-title"><figcaption><p>Canada · {escape(period)} · NAICS 7225</p><h2 id="location-chart-title">Which types of restaurants make up the count?</h2></figcaption>
<ul>{"".join(rows)}</ul><p>Each strip represents all locations in its employment category.</p></figure>'''
