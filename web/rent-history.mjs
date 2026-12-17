import {amount, money, pct, sizeGroups, sizeMatch} from './model.mjs';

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
function card(edition,row,model,choose) {
  const block=make('article');
  block.append(make('h3',edition.year));
  if(model.status!=='ok') {
    block.append(make('p',model.status==='boundary'?'Too close to a published revenue cutoff.':
      model.status==='unreliable'?'Some figures are missing or fall outside this revenue group.':
      'No matching revenue group for this industry and region.'));
  } else {
    const {band,net,limit,payroll,referenceRent,margin}=model;
    const note=Math.abs(net)<.5?'Near break-even':money(Math.abs(net))+(net>0?' profit':' loss');
    block.append(make('strong',note,net<-.5?'negative':'positive'),
      make('p',limit>=0?'Break-even rent '+money(limit):'A loss even at zero rent.'),
      make('p','Revenue group '+band,'band'));
    const values=make('dl');
    for(const [term,value] of [['Net margin',margin],['Payroll costs',payroll],['Rent',referenceRent]]) {
      values.append(make('dt',term),make('dd',pct(value)));
    }
    block.append(make('small','Group averages as a share of sales'),values);
    if(model.caution) block.append(make('small','Use caution. At least one industry total has quality grade E.'));
    if(limit>=0 && limit<=5000000) {
      const button=make('button','Try '+money(limit)+' rent');
      button.type='button';
      button.setAttribute('aria-label','Use '+edition.year+' break-even rent of '+money(limit));
      button.onclick=()=>choose(Math.round(limit));
      block.append(button);
    }
    if(row.counts) block.append(link(row.cities+' · Dec '+edition.year+' employer counts',row.counts));
  }
  block.append(link('ISED '+edition.year+' · checked '+edition.checked_at.slice(0,10),edition.source));
  return block;
}

export function setupHistory(editions,geos) {
  const view=document.getElementById('rent-history'), cache=new Map();
  const sales=el('sales'), rent=el('rent'), slider=el('slider');
  let selection='', active, scroll=location.hash==='#rent-history';
  function setRent(value) {
    rent.value=value;
    draw();
  }
  function draw() {
    const revenue=amount(sales.value), lease=amount(rent.value);
    const validSales=Number.isInteger(revenue)&&revenue>=30000&&revenue<=5000000;
    const validRent=Number.isInteger(lease)&&lease>=0&&lease<=5000000;
    sales.setAttribute('aria-invalid',String(!validSales));
    rent.setAttribute('aria-invalid',String(!validRent));
    if(!validSales || !validRent) {
      el('result').textContent=!validSales?'Enter annual sales of $30,000 to $5 million in whole dollars.':
        'Enter rent from $0 to $5 million in whole dollars.';
      el('cards').replaceChildren();
      return;
    }
    if(!active) return;
    const records=editions.map(ed=>{
      const row=active.data.years[ed.year]?.[active.area];
      return {ed,row,model:estimate(row,revenue,lease)};
    });
    const usable=records.filter(r=>r.model.status==='ok');
    // Keep a fixed scale while dragging. Only direct entry or a new sales amount can expand it.
    const ceiling=Math.max(10000, ...usable.map(r=>r.model.limit*1.4));
    const max=Math.min(5000000,Math.ceil(ceiling/1000)*1000);
    slider.max=Math.max(max,lease);
    slider.value=lease;
    slider.setAttribute('aria-valuetext',money(lease)+' annual rent');
    el('value').textContent=money(lease);
    const profitable=usable.filter(r=>r.model.net>=-.5);
    el('result').textContent=usable.length?
      'At '+money(revenue)+' in sales and '+money(lease)+' in annual rent, '+profitable.length+' of '+usable.length+
      ' matched years would cover costs.':
      'No reliable match at this sales level. Check the reasons below or try another region.';
    el('cards').replaceChildren(...records.map(r=>card(r.ed,r.row,r.model,setRent)));
  }
  sales.oninput=rent.oninput=draw;
  slider.oninput=()=>setRent(slider.value);
  el('reset').onclick=()=>{sales.value=750000;setRent(85000);};
  return async function update(profile,area) {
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
    el('share').href='?'+new URLSearchParams({code:profile.code,area})+'#rent-history';
    const sector=profile.code.slice(0,2);
    try {
      if(!cache.has(sector)) cache.set(sector,fetch('../data/rent-history/'+sector+'.json').then(response=>{
        if(!response.ok) throw Error();
        return response.json();
      }));
      const data=(await cache.get(sector))[profile.code];
      if(selection!==id) return;
      active={data,area};
      if(data.sector) {
        const params=new URLSearchParams({edition:'2002 entrants',group:'0',a:data.sector,b:'Business sector',years:'5'});
        el('related').append(link('Survival rates for '+data.sector,'https://coolcode.ca/businesssurvival/#'+params),
          ' · Broader national industry, businesses that started in 2002. Where shown, local counts use four-digit industry groups.');
      }
      draw();
      if(scroll) {view.scrollIntoView();scroll=false;}
    } catch {
      cache.delete(sector);
      if(selection===id) el('result').textContent='The annual figures could not load. Reload to try again. The single-year calculator above still works.';
    }
  };
}
