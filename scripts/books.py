"""A worked comparison of company counts and net dollar amounts."""
import json
from html import escape


def books(stage, profiles, meta, presets, regions):
    selected = [code for code in presets if code in profiles]
    if not selected:
        return ''
    edition = dict(year=meta['year'], places=regions, profiles={})
    for code, p in profiles.items():
        rows = {}
        for area, c in p['areas'].items():
            rows[area] = [c['n'], c['profitable'], c['mean'][2], c['q'][2],
                          *c.get('group_means', [None, None])]
        edition['profiles'][code] = [p['name'], rows]
    path = stage/'data'/'outcomes.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(edition, ensure_ascii=False, separators=(',', ':'))+'\n')
    buttons = ''.join(f'<button type="button" data-example="{code}">{escape(presets[code])}</button>'
                      for code in selected)
    p = profiles[selected[0]]
    r = p['areas']['00']
    fallback = ''
    if r['profitable'] is not None and r['mean'][2] is not None:
        fallback = (f"Of {r['n']:,} businesses in {escape(p['name'])} in Canada, {r['profitable']:g}% were profitable. "
                    f"The mean net result across the group was {'−' if r['mean'][2]<0 else ''}${abs(r['mean'][2]):,}.")
    src = meta["resources"]
    return f"""<section id="books" aria-labelledby="book-title" data-first="{selected[0]}" data-year="{meta['year']}">
<p class="eyebrow">Reading the books · {meta['year']} · Canada</p>
<h2 id="book-title">Can most businesses turn a profit while the average is a loss?</h2>
<details id="book-fallback"><summary>Check the example without the interactive chart</summary>{fallback} <a href="./records/{selected[0]}/">Open the financial profile</a></details>
<div id="book-tools" hidden>
  <div class="book-quick">{buttons}<button id="book-random" type="button">Another surprise →</button></div>
  <div class="book-input"><label>Industry<select id="book-industry"></select></label>
    <label>Region<select id="book-region"></select></label></div>
  <div id="book-stats"></div>
  <div class="book-quick" id="guess"><b>Guess the overall average</b>
    <button type="button" data-sign="1">Profit</button><button type="button" data-sign="-1">Loss</button>
    <button type="button" data-sign="">Just show me</button></div>
  <div id="book-result" role="status"></div>
  <div class="book-next"><a id="book-profile">See the industry figures →</a><a id="book-link">Link to this view</a>
    <button type="button" id="book-hide">Hide answer</button></div>
</div>
<p class="book-note">Incorporated and unincorporated businesses with $30,000 to $5 million in annual revenue. All amounts in Canadian dollars.</p>
<details><summary>Check the source figures and grades</summary>
<p id="book-keys"></p><p>In ISED’s <a href="{escape(src['profits'])}">profitable and non-profitable business file</a>,
read the profitable percentage, average net profit for profitable businesses and average net loss for the other group.
The overall mean is the whole-industry net profit or loss in <a href="{escape(src['expenses'])}">total expenses</a>.
The business count comes from <a href="{escape(src['revenue'])}">total revenue</a>. Dollar fields use thousands. Multiply by 1,000.</p>
<p>Published values are rounded independently. The two groups help explain the result, but rounded inputs may not reproduce it exactly. Missing figures remain unavailable.
<a href="{escape(src['dictionary'])}">Read ISED’s quality grades</a>. Grade E calls for caution. Source files checked {escape(meta['checked_at'][:10])}.</p></details></section>"""
