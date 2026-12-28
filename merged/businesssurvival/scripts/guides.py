"""Build four independently readable reference tables from reviewed source figures."""
from html import escape
import json
from urllib.parse import urlencode

PAGES = {
    'sector': ('business-survival-rates-canada', 'Canadian business survival rates after 1, 5, 10 and 20 years',
               'How many businesses in Canada make it to year 10?', 'Sector', 10, 'Goods-producing', 'Services-producing'),
    'size': ('starting-employees', 'Canadian business survival by number of employees at launch',
             'Does starting size make a difference?', 'Starting workforce', 5, '1–4 employees', '20–99 employees'),
    'ownership': ('business-ownership', 'Survival rates of women-owned businesses in Canada',
                  'How long do women-owned businesses stay open?', 'Ownership', 10, 'Majority female-owned', 'Equally owned'),
    'industry': ('industry-2002', 'Seven-year survival by industry for Canadian firms started in 2002',
                 'Which industries had the most firms still operating after seven years?', 'Industry', 7,
                 'Accommodation and food services', 'Health care and social assistance'),
}


def interpretation(key, series, a, b, year):
    x, y = series[a], series[b]
    if key == 'sector':
        ca = series['Canada']
        return (
            f'In Canada, {ca[1]:.1f}% of new small businesses were still operating after one year, '
            f'{ca[5]:.1f}% after five and {ca[10]:.1f}% after ten, according to ISED’s 2025 report.',
            'When does the figure fall below half?',
            f'The Canadian average is {ca[9]:.1f}% at nine years and {ca[10]:.1f}% at ten. '
            f'At ten years, goods producers were {x[10]-y[10]:.1f} percentage points ahead of service businesses. '
            f'By year 20 the national figure is {ca[20]:.1f}%. Each duration draws on the entry years that can be observed that long.',
            'ISED covers small businesses with 1–99 employees. Goods exclude utilities and services exclude management of companies and enterprises. '
            'An exit can have many causes. The share that stopped operating cannot tell you how many went bankrupt.')
    if key == 'size':
        return (
            f'After five years, {x[5]:.1f}% of Canadian firms that started with 1–4 employees were operating, '
            f'compared with {series["5–19 employees"][5]:.1f}% for 5–19 and {y[5]:.1f}% for 20–99.',
            'How does the gap change with age?',
            f'At one year the largest starting group led the smallest by {y[1]-x[1]:.1f} percentage points. '
            f'The difference was {y[5]-x[5]:.1f} points at five years and {y[10]-x[10]:.1f} at ten. '
            'Compare firms by the number of employees when they opened, even if the head count changed later.',
            'A business starting with three employees stays in the 1–4 row if it later hires ten more. '
            'Businesses with no employees at entry do not appear in this comparison. Industry mix and other differences could affect these results.')
    if key == 'ownership':
        male = series['Majority male-owned']
        return (
            f'ISED estimates that {x[5]:.1f}% of majority female-owned private businesses in Canada were operating after five years '
            f'and {x[10]:.1f}% after ten. The published series runs to year 17.',
            'Why is the nationwide rate different?',
            f'At ten years the majority male-owned figure was {male[10]:.1f}% and the equally owned figure was {y[10]:.1f}%. '
            'This table covers private enterprises with available ownership information. The national sector table includes a different set of businesses. '
            'That difference in coverage matters even if you choose the same duration.',
            'The labels follow the ownership categories in figure 6. A business with equal ownership is in its own row. '
            'These comparisons do not isolate a causal effect of ownership or control for starting size and industry.')
    names = [k for k in series if not k.endswith(' sector')]
    first = max(names, key=lambda k: series[k][year])
    last = min(names, key=lambda k: series[k][year])
    return (
        f'Among industries with published estimates for Canadian firms that entered in 2002, '
        f'{first.lower()} had the highest seven-year survival estimate ({series[first][year]:.0f}%). '
        f'{last} had the lowest ({series[last][year]:.0f}%).',
        'What changed between the first and seventh years?',
        f'For accommodation and food services the estimate went from {x[1]:.0f}% to {x[7]:.0f}%. '
        f'For health care and social assistance it went from {y[1]:.0f}% to {y[7]:.0f}%. '
        f'The gap between these two industries grew from {y[1]-x[1]:.0f} to {y[7]-x[7]:.0f} percentage points. '
        'Accommodation and food services includes more than restaurants.',
        'Statistics Canada followed one group of new firms through 2009. Treat these as historical estimates. '
        'Utilities has no published estimate. The business sector row provides an overall reference. The industry ranking omits the overlapping goods and services subtotals.')


def publish(stage, tool):
    data = json.loads((stage / 'data/survival.json').read_text())
    links = []
    for key, (slug, title, heading, label, year, a, b) in PAGES.items():
        study = key == 'industry'
        edition = '2002 entrants' if study else '2025'
        groups = data[edition]
        index = next(i for i, g in enumerate(groups) if g['label'] == label)
        source, series = groups[index]['source'], groups[index]['series']
        if any(len(row) != len(series[a]) or row[0] != 100 or
               any(not 0 <= v <= 100 for v in row) for row in series.values()):
            raise ValueError(f'Check the rates in {label}')
        lead, sub, note, scope = interpretation(key, series, a, b, year)
        ages = [1, 3, 5, 7] if study else [1, 5, 10, 17 if key == 'ownership' else 20]
        ordered = list(series)
        if study:
            ordered = ['Business sector'] + sorted((k for k in series if not k.endswith(' sector')),
                                                    key=lambda k: -series[k][year])
        def pct(n):
            return f'{n:.0f}%' if study else f'{n:.1f}%'
        def compare(left, right, duration):
            return '../#' + escape(urlencode(dict(edition=edition, group=index, a=left, b=right, years=duration)))
        bars, rows = [], []
        for name in ordered:
            values = series[name]
            cells = ''.join(f'<td>{pct(values[n])}</td>' for n in ages)
            rows.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
            target = 'Business sector' if study and name != 'Business sector' else (b if name == a else a)
            bars.append(f'<li><a href="{compare(name,target,year)}">{escape(name)}</a>'
                        f'<span>{pct(values[year])}</span><i aria-hidden="true"><b style="width:{values[year]}%"></b></i></li>')
        label_text = 'Statistics Canada · Table 2 · 2002 entrants' if study else f'ISED · Key Small Business Statistics 2025 · Figure {4+index}'
        method = ('The table expresses the published survival probabilities as percentages. The estimates refer to firms entering in 2002 only.'
                  if study else 'ISED averages the entry years it can follow for each duration. Later durations can include fewer groups. '
                  'Subtracting two ages does not give the number of firms that closed in between. Each line is a separate published group average.')
        licence = ('<a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>' if study else
                   '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>')
        head = ''.join(f'<th scope="col">{n} yr</th>' for n in ages)
        related = ''.join(f'<li><a href="../{v[0]}/">{v[1]}</a></li>' for v in PAGES.values() if v[0] != slug)
        html = f"""<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · CoolCode</title><meta name="description" content="{escape(lead)}">
<link rel="canonical" href="https://coolcode.ca{tool['url']}{slug}/"><link rel="icon" href="../mark.svg">
<link rel="stylesheet" href="../common.css"><link rel="stylesheet" href="../style.css">
<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head>
<body data-tool-id="businesssurvival"><a class="skip" href="#main">Skip to content</a>
<header><a href="../"><img src="../mark.svg" width="34" alt=""> Business Survival</a><nav><a href="#table">Rates by year</a><a href="#sources">Source</a></nav></header>
<main class="reference" id="main" data-no-coolcode-discovery><div class="intro">
<div class="kicker">{label_text}</div><h1>{heading}</h1><p>{escape(lead)}</p></div>
<div class="survival-grid"><section class="panel"><h2>Still operating at {year} years</h2>
<p class="sub">Each full track represents 100%. Select a group to compare its full history.</p>
<ul class="rates">{''.join(bars)}</ul></section>
<div><section class="reading"><h2>{sub}</h2><p>{escape(note)}</p>
<a href="{compare(a,b,year)}">Explore these curves at year {year} →</a></section>
<section><h2>Who is included?</h2><p>{escape(scope)}</p></section></div></div>
<section id="table"><h2>Survival by time since entry</h2>
<table><caption>Share still operating after each duration · {label_text}</caption>
<thead><tr><th scope="col">{escape(label)}</th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></section>
<section id="sources"><h2>Reading the source</h2><p>{method} Continued operation says nothing about profits.</p>
<p>Adapted from <a href="{escape(source)}">{label_text}</a> under the {licence}.
<a href="../data/survival.json">Download the underlying rates (JSON)</a>.</p></section>
<section><h2>Other Canadian business comparisons</h2><ul>{related}</ul></section></main>
<footer>By Jeffrey Dyer <a href="../../">Business Bench</a> <a href="../">Business Survival</a> <a href="https://coolcode.ca/">CoolCode.ca</a></footer></body></html>"""
        (stage / slug).mkdir()
        (stage / slug / 'index.html').write_text(html, encoding='utf-8')
        links.append(f'<li><a href="./{slug}/">{title}</a></li>')
    path = stage / 'index.html'
    path.write_text(path.read_text().replace('<!-- rate-guides -->',
                    '<section><h2>Canadian business survival tables</h2><ul>' + ''.join(links) + '</ul></section>'))
