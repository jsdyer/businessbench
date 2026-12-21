"""Two-industry comparisons, generated from the same cohorts as each profile."""
from html import escape

TITLE = 'Compare profit and costs across Canadian industries'
DESCRIPTION = 'Pick two industries in one Canadian region. Compare profit per $100 of revenue, the share of businesses earning a profit, annual rent and expenses.'


def compact(profiles, geos):
    rows = []
    for p in sorted(profiles.values(), key=lambda r:r['name'].casefold()):
        areas = {key:{field:group[field] for field in ('mean','q','n','profitable')}
                 for key, group in p['areas'].items()}
        rows.append(dict(code=p['code'], name=p['name'], aliases=p['aliases'], areas=areas))
    return dict(rows=rows, geos=geos)


def page(profiles, meta, examples):
    links = []
    for label,(left,right) in examples.items():
        if left == right or left not in profiles or right not in profiles:
            raise ValueError('Select two distinct published profiles for '+label)
        links.append(f'<a href="?left={left}&amp;right={right}&amp;area=00">{escape(label)}</a>')
    first,second = next(iter(examples.values()))
    pair = [profiles[first],profiles[second]]
    headings = ''.join(f'<th scope="col"><a href="../records/{p["code"]}/">{escape(p["name"])}</a></th>' for p in pair)
    def dollars(group,index):
        amount = group['mean'][index]
        if amount is None:
            return 'Unavailable'
        return f'${amount:,.0f}' + (' (E)' if group['q'][index]=='E' else '')
    fallback = ''.join(f'<tr><th scope="row">{label}</th>'+''.join(
        '<td>'+dollars(p['areas']['00'],i)+'</td>' for p in pair)+'</tr>'
        for label,i in [('Revenue',0),('Expenses',1),('Net profit',2),('Rent',5)])
    controls = ''.join(f'''<div class="choice">
<label for="{key}-search"><span class="pair-key">{"A" if key == "left" else "B"}</span>{title}</label>
<strong id="{key}-name"></strong>
<input id="{key}-search" type="search" autocomplete="off" placeholder="Search by name or NAICS" aria-controls="{key}-matches" aria-describedby="{key}-name {key}-count">
<p id="{key}-count" role="status"></p><ul id="{key}-matches" class="pick-list"></ul></div>''' for key,title in [('left','First industry'),('right','Second industry')])
    return f'''<div class="duo" data-first="{first}" data-second="{second}" data-year="{meta['year']}">
<p class="eyebrow">Business Bench · {meta['year']} · Canadian dollars</p>
<h1>What’s left from $100 in sales?</h1>
<p class="lead">Compare two industries in the same region. See how much they kept and what share of businesses made a profit.</p>
<nav class="pair-examples interactive" aria-label="Compare another pair in this region">{''.join(links)}</nav>
<p id="duo-loading" class="interactive" role="status">Loading {len(profiles):,} industry profiles…</p>
<div id="duo-controls" hidden>
<div class="choices">{controls}</div>
<div class="duo-actions"><label>Region for both<select id="both-region"></select></label>
<button id="duo-swap" type="button"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7h18l-4-4M21 17H3l4 4"/></svg>Swap industries</button>
<button id="duo-copy" type="button">Copy link</button>
<a id="duo-link">Link to this comparison</a></div>
<p id="duo-status" role="status"></p></div>
<section id="duo-result" aria-live="polite" aria-atomic="true">
<h2>National example · annual means</h2><table><thead><tr><th>CAD</th>{headings}</tr></thead><tbody>{fallback}</tbody></table>
<noscript>Enable JavaScript to change industries or region. Both links above open the full national profiles.</noscript></section>
<section class="sources"><h2>What the comparison means</h2>
<p>These are incorporated and unincorporated businesses with $30,000 to $5 million in annual revenue. Broad industry groups can include a narrower group you choose. Their counts may overlap.</p>
<p>Profit per $100 divides published mean net profit by mean revenue and multiplies by 100. A few large profits or losses can move that figure. The profitable share counts each business once. Neither measure predicts what a new business will earn.</p>
<p>Rent is already in expenses. Published amounts can round separately. Missing or withheld values stay unavailable. An E marks an estimate to use with caution. Open a profile for the complete grades.</p>
<p>Figures for {meta['year']} · Source checked {escape(meta['checked_at'][:10])} UTC · <a href="{escape(meta['source'])}">ISED Financial Performance Data</a> · <a href="{escape(meta['resources']['dictionary'])}">Data dictionary</a> · <a href="../data/benchmarks.csv">Download figures</a></p>
<p>Search runs here in your browser. Shared links include the two industry codes and region.</p></section>
<script type="module" src="../industries.mjs"></script></div>'''
