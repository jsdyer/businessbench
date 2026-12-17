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
<p><a href="#rent-history">Compare the same sales and rent across years ↓</a></p>
<div class="rent-picks" role="group" aria-label="Try an industry">{buttons}</div>
<div class="rent-panel">
<div class="rent-controls">
<div class="rent-fields"><label for="rent-find">Filter {len(profiles):,} industries by name or NAICS code</label>
<input id="rent-find" type="search" placeholder="Try photography or 54192" autocomplete="off">
<p id="rent-matches" role="status"></p>
<label for="rent-industry">Industry</label><select id="rent-industry"></select>
<label for="rent-area">Region</label><select id="rent-area"></select>
<p id="rent-scope" class="lease-scope" role="status" hidden></p></div>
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
{historical()}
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


def historical(inline=False):
    jump = ('<a href="#region">Change region</a>' if inline else
            '<a href="#rent-lab">Change industry or region</a>')
    copy = ('<button id="use-figures" type="button">Copy sales and rent from above</button>'
            '<p id="copy-note" role="status"></p>' if inline else '')
    return f"""<section id="rent-history" hidden aria-labelledby="history-heading">
<p class="eyebrow" id="history-industry"></p>
<h2 id="history-heading">{'Test the same lease across years' if inline else 'Would the same rent have worked in other years?'}</h2>
<p>Try the example or enter your own figures in CAD. We use costs from businesses with similar sales each year. Your figures stay here. {jump}</p>
{copy}
<p id="history-scope" class="lease-scope" role="status" hidden></p>
<p id="history-return"></p>

<div class="history-inputs">
<label>Annual sales ($)<input inputmode="decimal" autocomplete="off" id="history-sales" value="750000" maxlength="16"></label>
<label>Rent ($)<input inputmode="decimal" autocomplete="off" id="history-rent" value="85000" maxlength="16"></label>
<label>Rent period<select id="history-period"><option value="year">Annual</option><option value="month">Monthly</option></select></label>
<label>Annual profit goal ($)<input inputmode="decimal" autocomplete="off" id="history-goal" value="0" maxlength="16"></label>
</div>
<label class="lease-slider">Adjust <span id="history-unit">annual</span> rent · <span id="history-value"></span><input type="range" id="history-slider" min="0" max="200000" step="1" value="85000"></label>
<div class="history-actions"><button id="history-reset" type="button">Reset example</button><a id="history-share">Link to this industry and region</a></div>
<p id="history-result" role="status"></p>
<div id="history-chart"></div>
<p>Each estimate uses that year’s dollars and revenue range. Business mix, industry definitions and methods can change. Suggested rents round down to whole dollars so they stay within the modelled limit.</p>
<details id="history-breakdown"{"" if inline else " open"}><summary>Revenue ranges, costs and sources by year</summary>
<div id="history-cards"></div></details>
<p id="history-related"></p>
<details><summary>How to read these estimates</summary>
<p>Break-even rent is the annual amount left after other costs. Switching to monthly rent rounds the display to cents and keeps the original annual amount until you edit the rent. We add each group’s mean rent back to mean net profit, divide by mean revenue and apply that share to your sales. We subtract your proposed rent once. Your annual profit goal is the amount you want left after all costs. Zero means break-even. Switching the rent period converts the amount to the nearest cent. We subtract the goal from each break-even rent, then divide the smallest result by 12 and round down to a whole monthly dollar. The displayed amounts are estimates. A small difference could be due to rounding.</p>
<p>Each benchmark uses the same industry code, matching industry name and region. Sales select a new revenue group each year. We skip gaps and values within $1,000 of an interior threshold. A missing record never becomes a national estimate. We also omit 203 groups with invalid revenue cutoffs in 2019 and four with out-of-range mean sales in 2021.</p>
<p>These are separate examples in each year’s dollars. ISED cautions that methods can change across editions. Business mix, industry definitions and the value of a dollar can change too. These estimates cannot establish what a particular business earned.</p>
<p>The payroll comparison combines two published cost lines, wages and benefits plus labour and commissions. Some commissions may go to outside workers. The source gives quality grades for industry totals only. Your figures stay in this tab and are omitted from every link.</p>
</details></section>"""
