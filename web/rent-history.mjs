import {amount, money, pct, sizeGroups, sizeMatch} from './model.mjs';

export function regionNotice(requested,area,geos) {
  if(!requested || requested===area || area!=='00') return '';
  const name=Object.hasOwn(geos,requested)?geos[requested]:'the requested region';
  return 'No benchmark for '+name+' in this industry. Showing Canada.';
}

// A suggested amount must meet the very same unrounded annual target
// used when counting successful years, even after it is applied.
export function suggestedRent(limit,goal) {
  if(!Number.isFinite(limit) || !Number.isFinite(goal) || goal<0 || limit<goal) return null;
  const annual=Math.floor(limit-goal);
  return annual<=5000000 ? annual : null;
}

export function estimate(row,sales,rent) {
  if (!Number.isFinite(sales) || sales<30000 || sales>5000000 ||
      !Number.isFinite(rent) || rent<0 || rent>5000000) return {status:'invalid'};
  if(!row) return {status:'missing'};
  const match=sizeMatch(sizeGroups({quartiles:row.sales,quartile_profits:row.profit,revenue_edges:row.bounds}),sales);
  if(match.status!=='inside') return {status:match.status};
  const {index:i, group:g}=match;
  const baseRent=row.rent[i];
  if(!Number.isFinite(g.sales) || g.sales<=0 || g.sales<g.low-1000 || g.sales>g.high+1000 ||
    !Number.isFinite(g.profit) || !Number.isFinite(baseRent) || baseRent<0) return {status:'unreliable'};
  const limit=(g.profit+baseRent)*sales/g.sales;
  const wages=row.wages[i], labour=row.labour[i];
  const payroll=[wages,labour].every(v=>Number.isFinite(v)&&v>=0)?100*(wages+labour)/g.sales:null;
  return {status:'ok',band:g.range,limit,net:limit-rent,margin:g.margin,payroll,
    referenceRent:100*baseRent/g.sales,caution:row.caution};
}

// Omitted years do not contribute a zero or inflate the success rate.
export function leaseSummary(records,goal) {
  const usable=records.filter(r=>r.model.status==='ok');
  if(!usable.length || !Number.isFinite(goal) || goal<0) return null;
  const binding=usable.reduce((a,b)=>a.model.limit<=b.model.limit?a:b);
  const available=binding.model.limit-goal;
  return {
    matched:usable.length,
    met:usable.filter(r=>r.model.net>=goal).length,
    year:binding.ed.year,
    monthly:available<0?null:Math.floor(available/12)
  };
}

// A town pair belongs to the original employer-count edition, even when
// that edition doesn't have an ISED financial release for the same year.
const countEditions=new Map([
  ['33100663','Dec 2022'],['33100719','Jun 2023'],['33100808','Dec 2023'],
  ['33100763','Jun 2024'],['33100766','Dec 2024'],['33101016','Jun 2025'],
  ['33101097','Dec 2025'],['33101176','Jun 2026']
]);
export function returnToTowns(params,code,area) {
  const edition=params.get('edition'),a=params.get('a'),b=params.get('b');
  if(!/^\d{4}$/.test(code) || !countEditions.has(edition) || a===b ||
      ![a,b].every(v=>/^\d{7}$/.test(v)&&v.startsWith(area))) return null;
  const query=new URLSearchParams({edition,industry:code,a,b});
  return {label:countEditions.get(edition),url:'https://coolcode.ca/mainstreetcensus/?'+query+'#result'};
}

const entered=value=>Number.isInteger(value)?money(value):
  value.toLocaleString('en-CA',{style:'currency',currency:'CAD'});
const el=id=>document.getElementById('history-'+id);
function make(tag,text,cls) {
  const node=document.createElement(tag);
  if(text!==undefined) node.textContent=text;
  if(cls) node.className=cls;
  return node;
}
function link(text,url) {
  const a=make('a',text);
  a.href=url;
  a.referrerPolicy='no-referrer';
  return a;
}
function netLabel(net) {
  return Math.abs(net)<1?(net<0?'Loss under $1':'Near break-even'):money(Math.abs(net))+(net>0?' profit':' loss');
}

function drawChart(records,goal) {
  const chart=el('chart');
  chart.replaceChildren();
  const valid=records.filter(r=>r.model.status==='ok');
  if(!valid.length) return;
  const max=Math.max(1,...valid.map(r=>Math.abs(r.model.net)));
  chart.append(make('h3','Estimated annual profit after rent'),
    make('p','Losses extend left of zero and profits right, on one scale. Choose a year to check the figures.'));
  for(const {ed,model} of records) {
    const row=make('div',undefined,'year-result');
    const year=make('button',ed.year);
    year.type='button';
    year.setAttribute('aria-label','Show the revenue group and source for '+ed.year);
    year.onclick=()=>{
      el('breakdown').open=true;
      const detail=el('year-'+ed.year);
      detail.focus({preventScroll:true});
      detail.scrollIntoView({block:'center'});
    };
    row.append(year);
    if(model.status==='ok') {
      const track=make('span',undefined,'year-track');
      const bar=make('i',undefined,model.net<0?'loss':'gain');
      const length=Math.abs(model.net)*50/max;
      bar.style.width=length+'%';
      bar.style.left=(model.net<0?50-length:50)+'%';
      track.setAttribute('aria-hidden','true');
      track.append(bar);
      const net=make('span',netLabel(model.net));
      if(goal>0) net.append(make('small',model.net>=goal?'Goal met':'Below goal'));
      row.append(track,net);
    } else {
      row.append(make('span',model.status==='boundary'?'Near a cutoff':'No reliable match','no-model'));
    }
    chart.append(row);
  }
}

function card(edition,row,model,choose,goal) {
  const block=make('article');
  block.id='history-year-'+edition.year;
  block.tabIndex=-1;
  block.append(make('h3',edition.year));
  if(model.status!=='ok') {
    block.append(make('p',model.status==='boundary'?'Too close to a published revenue cutoff.':
      model.status==='unreliable'?'Some figures are missing or fall outside this revenue group.':
      'No matching revenue group for this industry and region.'));
  } else {
    const {band,net,limit,payroll,referenceRent,margin}=model;
    const note=netLabel(net);
    block.append(make('strong',note,net<0?'negative':'positive'),
      make('p',limit>=0?'Break-even rent up to '+money(Math.floor(limit))+'/year':'A loss even at zero rent.'),
      make('p','Revenue group '+band,'band'));
    if(goal>0) block.append(make('p',limit>=goal?
      'For your goal, rent up to '+money(Math.floor((limit-goal)/12))+'/month.':
      'Below your goal even at zero rent.'));
    const values=make('dl');
    for(const [term,value] of [['Net margin',margin],['Payroll costs',payroll],['Rent',referenceRent]]) {
      values.append(make('dt',term),make('dd',pct(value)));
    }
    block.append(make('small','Group averages as a share of sales'),values);
    if(model.caution) block.append(make('small','Use caution. At least one industry total has quality grade E.'));
    const annual=suggestedRent(limit,goal);
    if(annual!==null) {
      const button=make('button','Try '+money(annual)+'/year'+(goal?' for your goal':''));
      button.type='button';
      button.setAttribute('aria-label',button.textContent+' · '+edition.year);
      button.onclick=()=>choose(annual);
      block.append(button);
    }
    if(row.counts) block.append(link(row.cities+' · Dec '+edition.year+' employer counts',row.counts));
  }
  block.append(link('ISED '+edition.year+' · checked '+edition.checked_at.slice(0,10),edition.source));
  return block;
}

export function setupHistory(editions,geos,{root="../",inline=false}={}) {
  const view=document.getElementById('rent-history'), cache=new Map();
  const sales=el('sales'), rent=el('rent'), slider=el('slider');
  const goal=el('goal'), period=el('period');
  const copy=document.getElementById('use-figures'), copyNote=document.getElementById('copy-note');
  let selection='', active, scroll=!inline&&location.hash==='#rent-history';
  const monthly=()=>period.value==='month';
  // Do not change a close outcome merely by displaying the monthly equivalent.
  let originalAnnual=null;
  function setRent(value) {
    originalAnnual=null;
    period.value='year';
    rent.value=value;
    draw();
  }
  function draw(drag=false) {
    const revenue=amount(sales.value), target=amount(goal.value);
    el('unit').textContent=monthly()?'monthly':'annual';
    const lease=originalAnnual ?? Math.round(amount(rent.value)*(monthly()?1200:100))/100;
    const validSales=Number.isFinite(revenue)&&revenue>=30000&&revenue<=5000000;
    const validRent=Number.isFinite(lease)&&lease>=0&&lease<=5000000;
    const validGoal=Number.isFinite(target)&&target>=0;
    sales.setAttribute('aria-invalid',String(!validSales));
    rent.setAttribute('aria-invalid',String(!validRent));
    goal.setAttribute('aria-invalid',String(!validGoal));
    slider.disabled=!validSales || !validRent || !validGoal || !active;
    if(slider.disabled) {
      el('result').textContent=!validSales?'Enter annual sales of $30,000 to $5 million.':
        !validRent?'Enter rent equivalent to $0 to $5 million a year.':
        !validGoal?'Enter a nonnegative annual profit goal. Use 0 for break-even.':el('result').textContent;
      el('cards').replaceChildren();
      el('chart').replaceChildren();
      slider.removeAttribute('aria-valuetext');
      el('value').textContent='';
      return;
    }
    const records=editions.map(ed=>{
      const row=active.data.years[ed.year]?.[active.area];
      return {ed,row,model:estimate(row,revenue,lease)};
    });
    // Keep a fixed scale while dragging. Direct entry can expand it.
    if(!drag) {
      const limits=records.filter(r=>r.model.status==='ok').map(r=>r.model.limit*1.4);
      const ceiling=Math.max(10000,lease,...limits);
      const annual=Math.min(5000000,Math.ceil(ceiling/1000)*1000);
      slider.max=monthly()?Math.min(416666,Math.ceil(annual/12)):annual;
    }
    slider.value=Math.round(amount(rent.value));
    slider.setAttribute('aria-valuetext',entered(amount(rent.value))+(monthly()?' monthly':' annual')+' rent');
    el('value').textContent=entered(amount(rent.value));
    const summary=leaseSummary(records,target);
    if(summary) {
      const {met,matched,monthly:capRent,year}=summary;
      const outcome=target>0?'meet your '+entered(target)+' annual profit goal':'cover costs';
      const cap=capRent===null?'Even free rent would fall short in '+year+'.':
        'Across all matches, the rent limit is about '+money(capRent)+'/month, set by '+year+'.';
      const terms=make('small',entered(revenue)+' in sales · '+entered(lease)+' in annual rent');
      el('result').replaceChildren(terms,make('strong',met+' of '+matched+' matched years would '+outcome+'.'),cap);
    } else el('result').textContent='No reliable match at this sales level. Check the reasons below or try another region.';
    drawChart(records,target);
    el('cards').replaceChildren(...records.map(r=>card(r.ed,r.row,r.model,setRent,target)));
  }
  for(const input of [sales,rent,goal]) input.oninput=()=>{
    if(input===rent) originalAnnual=null;
    if(copyNote) copyNote.textContent='';
    draw();
  };
  period.onchange=()=>{
    const value=amount(rent.value);
    if(Number.isFinite(value)) {
      const converted=monthly()?value/12:(originalAnnual ?? value*12);
      rent.value=converted.toFixed(2);
    }
    originalAnnual=monthly()&&Number.isFinite(value)?value:null;
    draw();
  };
  slider.oninput=()=>{
    originalAnnual=null;
    rent.value=slider.value;
    draw(true);
  };
  el('reset').onclick=()=>{
    if(copyNote) copyNote.textContent='';
    sales.value=750000;goal.value=0;setRent(85000);
  };
  if(copy) copy.onclick=()=>{
    sales.value=document.getElementById('revenue').value.trim();
    setRent(document.getElementById('rent-subtotal').value.trim());
    copyNote.textContent='Copied sales and annual rent only. Fill in any missing amounts here. '+
      'Changes above won’t update this copy.';
  };
  return async function update(profile,area,requested) {
    const scope=regionNotice(requested,area,geos);
    el('scope').hidden=!scope;
    el('scope').textContent=scope;
    const id=profile?profile.code+'-'+area:'';
    if(id===selection) return;
    selection=id;
    active=null;
    view.hidden=!profile;
    if(!profile) return;
    el('cards').replaceChildren();
    el('related').replaceChildren();
    el('industry').textContent=profile.name+' · '+geos[area]+' · NAICS '+profile.code;
    el('result').textContent='Checking annual revenue groups…';
    el('share').href=inline?'?area='+area+'#lease':'?'+new URLSearchParams({code:profile.code,area})+'#rent-history';
    el('return').replaceChildren();
    // Local employer counts can exist even when ISED withheld the regional
    // financial figures. Leave a way back without claiming a regional match.
    const fromArea=scope && Object.hasOwn(geos,requested) ? requested : area;
    const towns=returnToTowns(new URLSearchParams(location.search),profile.code,fromArea);
    if(towns) el('return').append(link('Return to your towns · '+towns.label+' employer counts',towns.url));
    draw();
    const sector=profile.code.slice(0,2);
    try {
      if(!cache.has(sector)) cache.set(sector,fetch(root+'data/rent-history/'+sector+'.json').then(response=>{
        if(!response.ok) throw Error();
        return response.json();
      }));
      const data=(await cache.get(sector))[profile.code];
      if(selection!==id) return;
      active={data,area};
      if(data.sector) {
        const params=new URLSearchParams({edition:'2002 entrants',group:'0',a:data.sector,b:'Business sector',years:'5'});
        el('related').append(link('Survival rates for '+data.sector,'https://coolcode.ca/businessbench/businesssurvival/#'+params),
          ' · Broader national industry, businesses that started in 2002. Where shown, local counts use four-digit industry groups.');
      }
      draw();
      if(scroll) {view.scrollIntoView();scroll=false;}
    } catch {
      cache.delete(sector);
      if(selection===id) {
        active=null;
        selection='';
        draw();
        el('result').textContent='The annual figures could not load. Reload to try again.';
      }
    }
  };
}
