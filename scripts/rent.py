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
    intro = ''
    if None not in (rent, profit) and rent >= 0 and 'E' not in (ca['q'][2], ca['q'][5]):
        result = profit - rent * .3
        outcome = ('Break-even' if result == 0 else
                   dollars(abs(result)) + (' annual loss' if result < 0 else ' annual profit'))
        intro = f'''<div id="rent-intro">
<p>National example · {escape(first['name'])} · Canada</p>
<small>{year} average · CAD per business</small>
<p>If rent rose 30%</p><strong>{outcome}</strong>
<p>Average rent was {dollars(rent)} a year. The published net result was {dollars(profit)}. This example keeps sales and other costs fixed.</p></div>'''
    r = meta['resources']
    return f'''<div class="rent-page">
<div class="rent-title"><h1>Rent and profit</h1>
<a class="lease-jump" href="#rent-history" hidden>Test your lease ↓</a></div>
{intro}
<noscript>Enable JavaScript for shared selections or to change the industry, region or rent.</noscript>
<p id="rent-loading" class="interactive" role="status">Loading industry and region choices…</p>
<section id="rent-lab" hidden aria-label="Rent and profit calculator">
<div class="rent-panel">
<div class="rent-result">
<p id="rent-group"></p><small>{year} average · CAD per business</small>
<p id="rent-warning" role="status"></p>
<div id="rent-output">
<div aria-live="polite" aria-atomic="true">
<p id="rent-condition"></p>
<h2 id="rent-head"></h2>
</div>
<div class="rent-adjust">
<div class="rent-picks" role="group" aria-label="Try an annual rent change">
<button data-rate="-20" aria-label="Decrease rent by 20%">−20%</button>
<button data-rate="0" aria-label="Keep the original rent">0%</button>
<button data-rate="10">+10%</button>
<button data-rate="20">+20%</button>
<button data-rate="30">+30%</button>
<button data-rate="100" aria-label="Double the rent">+100%</button>
</div>
<label for="rent-rate">Annual rent change <strong id="rent-percent"></strong></label>
<input type="range" id="rent-rate" min="-100" max="200" step="1" value="30">
</div>
<p class="rent-assumption">Sales and all other costs stay fixed.</p>
<div id="rent-chart"></div>
<p class="rent-axis">Annual net result · Losses extend left of zero.</p>
<p id="rent-cost"></p>
<p id="rent-limit"></p>
<a id="rent-share">Link to this example</a></div>
</div>
<div class="rent-controls" id="rent-controls">
<h2>Try another business</h2>
<div class="rent-picks" role="group" aria-label="Try an industry">{buttons}</div>
<div class="rent-fields"><label for="rent-find">Search {len(profiles):,} industries</label>
<input id="rent-find" type="search" placeholder="Name or NAICS code" autocomplete="off" aria-controls="rent-industry">
<p id="rent-matches" role="status"></p>
<label for="rent-industry">Industry</label><select id="rent-industry"></select>
<label for="rent-area">Region</label><select id="rent-area"></select>
<p id="rent-scope" class="lease-scope" role="status" hidden></p></div>
<a id="rent-preview" href="#rent-lab"></a>
<p id="rent-coverage"></p>
<a id="rent-profile">See all financial figures</a>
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
<script type="module" src="../rent.mjs?v=annual"></script>'''


def historical(inline=False):
    jump = ('<a href="#region">Change region</a>' if inline else
            '<a href="#rent-lab">Change industry or region</a>')
    copy = ('<button id="use-figures" type="button">Copy sales and rent from above</button>'
            '<p id="copy-note" role="status"></p>' if inline else '')
    return f"""<section id="rent-history" hidden aria-labelledby="history-heading">
<p class="eyebrow" id="history-industry"></p>
<h2 id="history-heading">{'Test the same lease across years' if inline else 'Would the same rent have worked in other years?'}</h2>
<p>Try the example or enter your own figures in CAD. Each year uses businesses with similar sales. {jump}</p>
<div class="lease-workspace">
<div class="lease-inputs">
<p class="lease-privacy">Your figures stay in this tab and out of shared links.</p>
{copy}
<p id="history-scope" class="lease-scope" role="status" hidden></p>
<p id="history-return"></p>

<div class="history-inputs">
<label>Annual sales ($)<input inputmode="decimal" autocomplete="off" id="history-sales" value="750000" maxlength="16"></label>
<label>Rent ($)<input inputmode="decimal" autocomplete="off" id="history-rent" value="85000" maxlength="16"></label>
<label>Rent period<select id="history-period"><option value="year">Annual</option><option value="month">Monthly</option></select></label>
<label>Annual profit goal ($)<input inputmode="decimal" autocomplete="off" id="history-goal" value="0" maxlength="16" aria-describedby="lease-goal-hint"></label>
</div>
<small id="lease-goal-hint">Set the profit goal to $0 to test break-even.</small>
<label class="lease-slider">Adjust <span id="history-unit">annual</span> rent · <span id="history-value"></span><input type="range" id="history-slider" min="0" max="200000" step="1" value="85000"></label>
<div class="history-actions"><button id="history-reset" type="button">Reset example</button><a id="history-share">Link to this industry and region</a></div>
</div>
<div class="lease-outcome">
<p id="history-result" role="status"></p>
<div id="history-chart"></div>
</div></div>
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
