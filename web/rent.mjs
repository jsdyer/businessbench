import {setupHistory,regionNotice} from './rent-history.mjs';
import {matching, marginScale, money, pct, rentScenario} from './model.mjs';

const el = id => document.getElementById('rent-' + id);
const industry = el('industry'), area = el('area'), rate = el('rate'), filter = el('find');
const picks = [...document.querySelectorAll('[data-example]')];
const changes = [...document.querySelectorAll('[data-rate]')];
const signed = n => (n > 0 ? '+' : '') + n + '%';

function draw(before, after) {
  const chart = el('chart'), scale = marginScale(before, after);
  chart.replaceChildren();
  for (const [i, amount] of [before, after].entries()) {
    const label = document.createElement('p'), track = document.createElement('div');
    const bar = document.createElement('span');
    label.textContent = (i ? 'After' : 'Before') + ' · ' + money(amount);
    track.setAttribute('aria-hidden', 'true');
    track.style.setProperty('--zero', scale.zero + '%');
    bar.style.left = scale.bars[i].start + '%';
    bar.style.width = scale.bars[i].width + '%';
    bar.className = amount < 0 ? 'loss' : 'gain';
    track.append(bar);
    chart.append(label,track);
  }
}

function threshold({profit, rent}, {threshold}) {
  if (profit === 0) return 'The published group average is already at break-even.';
  if (profit < -rent) return 'Even removing all rent would leave a loss of ' + money(-(profit + rent)) + ' a year.';
  if (profit < 0) return 'The group starts with a loss. Rent would have to fall by about ' +
    pct(-threshold) + ' to break even.';
  if (rent === 0) return 'The published rent rounds to zero. A percentage change cannot model a new lease here.';
  return 'A rise of about ' + pct(threshold) + ' in annual rent would use up the entire ' +
    money(profit) + ' profit. That’s roughly ' + money(profit / 12) + ' more each month.';
}

function start({rows, geos, editions}) {
  const history=setupHistory(editions,geos);
  const byCode = new Map(rows.map(r => [r.code,r]));
  const params = new URLSearchParams(location.search);
  const initial = rows.find(r => r.code === params.get('code') || r.aliases.includes(params.get('code')));
  if (/^-?\d+$/.test(params.get('change')) && +params.get('change') >= -100 && +params.get('change') <= 200)
    rate.value = params.get('change');

  // A temporary match while typing must not permanently change the region.
  let preferred = params.get('area') || '00';
  function render() {
    const p = byCode.get(industry.value), change = +rate.value;
    for (const b of picks) {
      const active = b.dataset.example === p?.code;
      b.setAttribute('aria-pressed', String(active));
      b.setAttribute('aria-disabled', String(active && !filter.value));
    }
    const notice = p ? regionNotice(preferred, area.value, geos) : '';
    el('scope').textContent = notice;
    el('scope').hidden = !notice;
    document.querySelector('.lease-jump').hidden = !p;
    for (const target of ['coverage','preview','profile']) el(target).hidden = !p;
    history(p,area.value,preferred);
    if (!p) return;
    for (const b of changes) {
      const active = +b.dataset.rate === change;
      b.setAttribute('aria-pressed', String(active));
      b.toggleAttribute('data-coolcode-action', !active);
    }
    const row = p.areas[area.value], model = rentScenario(row,change);
    el('percent').textContent = signed(change);
    rate.setAttribute('aria-valuetext', signed(change));
    el('group').textContent = p.name + ' · ' + geos[area.value];
    el('condition').textContent = change === 0 ? 'With rent unchanged' :
      'If rent ' + (change > 0 ? 'rose ' : 'fell ') + Math.abs(change) + '%';
    el('coverage').textContent = row.n.toLocaleString('en-CA') +
      ' businesses · Rent grade ' + (row.grades[0] || 'unavailable') +
      ' · Net result grade ' + (row.grades[1] || 'unavailable');
    el('profile').href = '../records/' + p.code + '/?area=' + area.value + '#financial-profile';
    el('share').href = '?' + new URLSearchParams({code:p.code, area:area.value, change}) + '#rent-lab';
    el('output').hidden = !model;
    el('warning').classList.toggle('caution', !model || row.grades.includes('E'));
    el('preview').textContent = model ? 'Annual result ' + money(row.profit) + ' → ' +
      money(model.result) + ' · See chart ↑' : 'Unavailable for this group ↑';
    if (!model) {
      el('warning').textContent = 'This example needs a published net result and a rent figure of zero or more. Try another region or industry.';
      return;
    }
    el('warning').textContent = row.grades.includes('E') ?
      'Grade E estimate · Use with caution' : '';
    el('cost').textContent = 'Annual rent moves from ' + money(row.rent) + ' to ' +
      money(model.newRent) + ' (' + money(Math.abs(model.difference)) +
      (change < 0 ? ' less' : ' extra') + ').';
    el('head').textContent = model.result === 0 ? 'Break-even' :
      money(Math.abs(model.result)) + (model.result < 0 ? ' annual loss' : ' annual profit');
    draw(row.profit, model.result);
    el('limit').textContent = threshold(row,model);
  }

  function regions() {
    const p = byCode.get(industry.value);
    industry.disabled = !industry.options.length;
    area.disabled = rate.disabled = !p;
    for (const b of changes) b.disabled = !p;
    document.querySelector('.rent-result').hidden = !p;
    area.replaceChildren();
    if (p) {
      for (const key of Object.keys(geos).sort()) {
        if (Object.hasOwn(p.areas,key)) area.add(new Option(geos[key],key));
      }
      area.value = Object.hasOwn(p.areas,preferred) ? preferred : '00';
    }
    render();
  }
  function list(code, missing=false) {
    const found = matching(rows,filter.value);
    const options = found.map(r => new Option(r.name + ' · ' + r.code,r.code));
    industry.replaceChildren(...options);
    if (found.some(r => r.code === code)) industry.value = code;
    if (missing) industry.selectedIndex = -1;
    el('matches').textContent = missing ? 'The requested industry is unavailable. Select another industry to continue.' : filter.value.trim() ?
      (found.length ? found.length + ' matching industries' : 'No matches. Try a broader name or a code.') : '';
    regions();
  }
  filter.value = '';
  list(initial?.code || picks[0].dataset.example, Boolean(params.get('code') && !initial));
  filter.oninput = () => list('');
  industry.onchange = () => {
    if (!filter.value.trim()) el('matches').textContent = '';
    regions();
  };
  area.onchange = () => { preferred = area.value; render(); };
  rate.oninput = render;
  for (const b of changes) b.onclick = () => {
    if (rate.value === b.dataset.rate) return;
    rate.value = b.dataset.rate;
    render();
  };
  for (const b of picks) b.onclick = () => {
    if (b.getAttribute('aria-disabled') === 'true') return;
    filter.value = '';
    list(b.dataset.example);
  };
  el('intro')?.remove();
  el('loading').hidden = true;
  el('lab').hidden = false;
  if (location.hash === '#rent-lab') el('lab').scrollIntoView();
}

fetch('../data/rent.json').then(r => {
  if (!r.ok) throw Error();
  return r.json();
}).then(start).catch(() => {
  el('loading').textContent = 'The calculator could not load. The national examples below are still available.';
});
