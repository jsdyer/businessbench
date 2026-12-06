"""Build a readable national comparison and the regional inputs for the same scenario."""
from html import escape

TITLE = 'How much rent do Canadian businesses pay by industry?'
DESCRIPTION = ('Compare average annual rent and profit in Canada by industry and region. '
               'Move the rent slider to find when a restaurant, shop or other business would break even.')


def compact(profiles, geos):
    rows = []
    for p in sorted(profiles.values(), key=lambda r: r['name'].casefold()):
        areas = {}
        for key, group in p['areas'].items():
            areas[key] = dict(n=group['n'], rent=group['mean'][5], profit=group['mean'][2],
                              grades=[group['q'][5], group['q'][2]])
        rows.append(dict(name=p['name'], code=p['code'], aliases=p['aliases'], areas=areas))
    return dict(rows=rows, geos=geos)


def dollars(amount):
    if amount is None:
        return 'Unavailable'
    return ('−' if amount < 0 else '') + f'${abs(amount):,.0f}'


def page(profiles, meta, examples):
    year = meta['year']
    links = buttons = ''
    for code, label in examples.items():
        p = profiles[code]
        row = p['areas']['00']
        rent, profit = row['mean'][5], row['mean'][2]
        after = None if None in (rent, profit) or rent < 0 else profit - rent * .3
        warning = ' · Grade E, use with caution' if 'E' in (row['q'][5],row['q'][2]) else ''
        links += f'''<tr><th scope="row"><a href="../records/{code}/">{escape(p['name'])}</a>{warning}</th>
<td>{dollars(rent)}</td><td>{dollars(profit)}</td><td>{dollars(after)}</td></tr>'''
        buttons += f'<button type="button" data-example="{code}">{escape(label)}</button>'
    first = profiles[next(iter(examples))]
    ca = first['areas']['00']
    rent, profit = ca['mean'][5], ca['mean'][2]
    lead = 'Pick an industry and move the slider to see how far profit can stretch.'
    if None not in (rent,profit) and rent >= 0 and 'E' not in (ca['q'][2],ca['q'][5]):
        after = profit - rent * .3
        lead = (f"Canadian example · {escape(first['name'])} ({ca['n']:,} businesses) "
                f"averaged {dollars(rent)} in rent and {dollars(profit)} in net profit. "
                f"If rent rose 30% for a full year and everything else stayed fixed, "
                f"the average would be <strong>{dollars(after)} per business</strong>.")
    r = meta['resources']
    return f'''<div class="rent-page">
<p class="eyebrow">Business Bench · {year} Canadian dollars per business</p>
<h1>How much rent would wipe out a business’s profit?</h1>
<p class="lead">{lead}</p>
<p id="rent-loading" class="interactive" role="status">Loading the regional calculator…</p>
<section id="rent-lab" hidden aria-label="Rent and profit calculator">
<div class="rent-picks" role="group" aria-label="Try an industry">{buttons}</div>
<div class="rent-panel">
<div class="rent-controls">
<div class="rent-fields"><label for="rent-find">Filter {len(profiles):,} industries by name or NAICS code</label>
<input id="rent-find" type="search" placeholder="Try photography or 54192" autocomplete="off">
<p id="rent-matches" role="status"></p>
<label for="rent-industry">Industry</label><select id="rent-industry"></select>
<label for="rent-area">Region</label><select id="rent-area"></select></div>
<div class="rent-adjust">
<label for="rent-rate">Change annual rent by <strong id="rent-percent"></strong></label>
<p id="rent-preview" aria-hidden="true"></p>
<input type="range" id="rent-rate" min="-100" max="200" step="1" value="30">
<div class="rent-picks" role="group" aria-label="Rent changes">
<button data-rate="-20">−20%</button><button data-rate="0">No change</button><button data-rate="10">+10%</button><button data-rate="30">+30%</button><button data-rate="100">Double</button>
</div></div></div>
<div class="rent-result" aria-live="polite" aria-atomic="true">
<p id="rent-group"></p><small>{year} · Canadian dollars per business</small><p id="rent-warning"></p>
<div id="rent-output">
<p id="rent-cost"></p>
<h2 id="rent-head"></h2>
<div id="rent-chart"></div>
<p class="rent-axis">Annual net result · Both bars share a zero line. Losses extend left.</p>
<p id="rent-limit"></p></div>
<a id="rent-profile">See all financial figures</a> · <a id="rent-share">Link to this example</a>
</div></div></section>
<section class="rent-table"><h2>What if rent rose 30% across Canada?</h2>
<p>This table always uses the national {year} averages and a 30% increase. Open an industry for the full report.</p>
<table><caption>Annual dollars per business, rounded</caption><thead><tr><th>Industry</th><th>Rent</th><th>Net profit</th><th>After rise</th></tr></thead><tbody>{links}</tbody></table></section>
<section><h2>What counts as rent here?</h2>
<p>We use the rent expense in the federal financial data. This is the published industry average. It cannot tell you the price of leasing a storefront or how much tenants alone pay. A business can have several locations.</p>
<p>Rent already counts toward expenses. Subtract only the <em>change</em> in rent from published net profit. Divide positive profit by rent to find the increase that would use it up. The model holds sales and all other costs constant. A negative result for the group average does not tell you how many individual businesses lost money.</p>
<p>Statistics Canada prepares the figures from tax records. ISED publishes them for incorporated and unincorporated businesses with annual revenue from $30,000 to $5 million. The means are rounded. Quality grades describe how much estimation was needed, from A (excellent) to E (use with caution). Missing amounts stay unavailable.</p>
<p>Reference year {year} · Files checked {escape(meta['checked_at'][:10])} UTC · Monthly source check</p>
<p><a href="{escape(meta['source'])}">ISED Financial Performance Data</a> · <a href="{escape(r['expenses'])}">Official expenses CSV</a> · <a href="{escape(r['dictionary'])}">Data dictionary</a> · <a href="../data/benchmarks.csv">Business Bench CSV</a> · <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a></p>
<p>The calculator runs in your browser. Example links include the industry, region and rent change.</p></section></div>
<script type="module" src="../rent.mjs"></script>'''
