import {containsIndustry,matching,money,pct,marginScale,perHundred,industryGap} from './model.mjs';

const $=id=>document.getElementById(id);
const node=(tag,text)=>{
  const element=document.createElement(tag);
  if(text!==undefined) element.textContent=text;
  return element;
};
const link=(label,url)=>{
  const a=node('a',label);
  a.href=url;
  return a;
};
const price=new Intl.NumberFormat('en-CA',{style:'currency',currency:'CAD'});
const sides=['left','right'];
const region=$('both-region');
const result=$('duo-result');
const defaults=document.querySelector('.duo').dataset;

// Always show the industry names with each measure, including in print.
function chart(title, rows, readings, share = false) {
  const panel = node('section');
  panel.className = 'pair-chart';
  panel.append(node('h3',title));
  const scale = share ? null : marginScale(...readings.map(reading=>reading?.value ?? null));
  rows.forEach((row, i)=>{
    const line = node('div');
    line.className = 'duo-line';
    const reading = readings[i];
    const heading = node('div');
    const badge = node('span',i===0?'A':'B');
    badge.className = 'pair-key';
    const name = node('span',row.name);
    if(rows[0].name===rows[1].name) name.append(' · '+row.code);
    const label = reading == null ? 'Unavailable' : share ? pct(reading)
      : price.format(reading.value)+(reading.caution?' (E)':'');
    heading.append(badge, name, node('strong',label));
    const track = node('div');
    track.className = 'duo-track';
    track.setAttribute('aria-hidden','true');
    track.style.setProperty('--zero',(scale?.zero ?? 0)+'%');
    if (reading != null) {
      const bar = node('i');
      bar.style.left = (share ? 0 : scale.bars[i].start)+'%';
      bar.style.width = (share ? reading : scale.bars[i].width)+'%';
      if (!share && reading.value<0) bar.className = 'negative';
      track.append(bar);
    } else {
      track.classList.add('unpublished');
    }
    line.append(heading,track);
    panel.append(line);
  });
  panel.append(node('small',share ? 'Each bar runs from 0% to 100% of businesses.'
    : 'Both bars use the same scale. The upright line marks zero.'));
  return panel;
}

function display(data){
  const byCode=new Map(data.rows.map(row=>[row.code,row]));
  const current={};
  for(const [code,name] of Object.entries(data.geos).sort(([a],[b])=>a.localeCompare(b))){
    region.add(new Option(name,code));
  }
  function clear(side){
    $(side+'-search').value='';
    $(side+'-count').textContent='';
    $(side+'-matches').replaceChildren();
  }
  function draw(push=false){
    const area=region.value, place=data.geos[area];
    const params=new URLSearchParams({left:current.left.code,right:current.right.code,area});
    $('duo-link').href='?'+params;
    $('duo-status').textContent='';
    for(const option of region.options){
      const a=current.left.areas[option.value], b=current.right.areas[option.value];
      const availability=a && b ? '' : a ? ' · A only' : b ? ' · B only' : ' · Neither published';
      option.textContent=data.geos[option.value]+availability;
    }
    if(push)history.pushState(null,'','?'+params);
    for(const a of document.querySelectorAll(".pair-examples a")){
      const target=new URL(a.href);
      target.searchParams.set("area",area);
      a.href=target.href;
      const example=['left','right'].map(side=>target.searchParams.get(side));
      if (sides.every(side=>example.includes(current[side].code))) a.setAttribute('aria-current','true');
      else a.removeAttribute('aria-current');
    }
    const rows=sides.map(side=>current[side]);
    for(const side of sides){
      const row=current[side];
      $(side+'-name').replaceChildren(row.name,node('small','NAICS '+row.code));
    }
    const groups=rows.map(r=>r.areas[area]);
    const margins=groups.map(perHundred);
    const title=node('h2',place+' · '+defaults.year);
    const scope=node('p','Annual revenue of $30,000 to $5 million');
    scope.className='pair-scope';
    result.replaceChildren(title,scope);
    const broad = rows.find((r,i)=>containsIndustry(r.code, rows[1-i].code));
    if (broad) {
      const narrow = rows.find(r=>r!==broad);
      const note=node("p", "NAICS "+broad.code+" includes "+narrow.code+". These groups overlap. Adding their business counts would count some businesses twice.");
      note.className="overlapping";
      result.append(note);
    }
    if(!groups.every(Boolean)){
      const note=node('p','No published group here for '+rows.filter((r,i)=>!groups[i]).map(r=>r.name).join(' or ')+'. ');
      const reset=node('button','Compare across Canada');
      reset.onclick=()=>{region.value='00';region.onchange();region.focus();};
      note.className='pair-missing';
      note.append(reset);
      result.append(note);
    }
    const charts=node('div');
    charts.className='pair-charts';
    charts.append(chart('Net profit per $100 in sales', rows, margins),
                  chart('Share of profitable businesses', rows, groups.map(g=>g?.profitable), true));
    const difference=node('p',industryGap(...groups));
    difference.className='pair-gap';
    result.append(charts,difference,node('h3','Annual figures'));
    const table=node('table'), head=table.createTHead().insertRow();
    const measure=node('th','Measure');
    measure.scope='col';
    head.append(measure);
    rows.forEach((row,i)=>{
      const cell=node('th');
      cell.scope='col';
      const href='../records/'+row.code+'/'+(groups[i]?'?area='+area:'#financial-profile');
      const badge=node('span',i===0?'A':'B');
      badge.className='pair-key';
      cell.append(badge,link(row.name,href),node('small','NAICS '+row.code+' · '+(groups[i]?'Open profile':'Open national profile')));
      head.append(cell);
    });
    const body=table.createTBody();
    function line(title,read){
      const tr=body.insertRow(), th=node('th',title);
      th.scope='row';
      tr.append(th);
      groups.forEach((group,i)=>{
        const cell=tr.insertCell();
        const badge=node('span',i===0?'A':'B');
        badge.className='pair-key';
        badge.setAttribute('aria-hidden','true');
        cell.append(badge,group?read(group):'Unavailable');
      });
    }
    line('Profitable businesses',g=>pct(g.profitable));
    line('Businesses in group',g=>g.n.toLocaleString('en-CA'));
    for(const [label,i] of [['Mean revenue',0],['Mean expenses',1],['Mean net profit',2],['Mean rent',5]]){
      line(label,g=>money(g.mean[i])+(g.mean[i]!==null&&g.q[i]==='E'?' (E)':''));
    }
    result.append(table,node('small','Annual figures in Canadian dollars. E means use with caution.'));
  }
  function restore(){
    const q=new URLSearchParams(location.search);
    current.left=byCode.get(q.get('left'))||byCode.get(defaults.first);
    // When a profile supplies just one code, prefer its reviewed example or a sibling.
    // Explicit pairs in shared links take priority, even if data are unavailable.
    let candidate=byCode.get(q.get('right'));
    if(!q.has("right") && byCode.has(q.get("left"))){
      const left=current.left.code, area=q.get("area")||"00";
      for(const a of document.querySelectorAll(".pair-examples a")){
        const pair=new URL(a.href).searchParams;
        const other=pair.get("left")===left ? pair.get("right")
          : pair.get("right")===left ? pair.get("left") : "";
        if(byCode.get(other)?.areas[area]) {candidate=byCode.get(other); break;}
      }
      if(!candidate) candidate=data.rows.find(row=>row.code!==left && row.areas[area] &&
        row.code.length===left.length && left.length>=3 && row.code.startsWith(left.slice(0,-1)));
    }
    current.right=candidate||byCode.get(defaults.second);
    if(current.left===current.right)current.right=byCode.get(current.left.code===defaults.first?defaults.second:defaults.first);
    region.value=Object.hasOwn(data.geos,q.get('area'))?q.get('area'):'00';
    sides.forEach(clear);
    draw();
    if(sides.some(side=>q.has(side)&&q.get(side)!==current[side].code)||(q.has('area')&&q.get('area')!==region.value)){
      result.prepend(node('p','This link had an unavailable or repeated selection. Check the industries and region above before using these figures.'));
    }
  }
  for(const side of sides){
    const search=$(side+'-search'), list=$(side+'-matches'), status=$(side+'-count');
    const other=side==='left'?'right':'left';
    search.oninput=()=>{
      list.replaceChildren();
      if(!search.value.trim()){status.textContent='';return;}
      const matches=matching(data.rows,search.value);
      status.textContent=matches.length?'Showing '+Math.min(matches.length,6)+' of '+matches.length+'. Choose a match.':'No match. Try a shorter name or code.';
      for(const row of matches.slice(0,6)){
        const li=node('li'), button=node('button',row.name+' · '+row.code);
        if(!row.areas[region.value]) button.append(node('small','No figures for '+data.geos[region.value]));
        else if(current[other]===row) button.append(node('small','Already selected · swap sides'));
        button.onclick=event=>{
          const eventFromKeyboard = event.detail === 0;
          if(current[other]===row)current[other]=current[side];
          current[side]=row;
          sides.forEach(clear);
          draw(true);
          if(eventFromKeyboard) search.focus({preventScroll:true});
        };
        li.append(button);list.append(li);
      }
    };
    list.onkeydown=e=>{
      if(!['ArrowUp','ArrowDown','Escape'].includes(e.key)) return;
      e.preventDefault();
      if(e.key==='Escape'){
        clear(side);
        search.focus();
        return;
      }
      const options=[...list.querySelectorAll('button')];
      const index=options.indexOf(e.target)+(e.key==='ArrowUp'?-1:1);
      (options[index]||search).focus();
    };
    search.onkeydown=e=>{
      if(e.isComposing)return;
      const button=list.querySelector('button');
      if(e.key==='Escape')clear(side);
      if(button && e.key==='Enter'){e.preventDefault();button.click();}
      if(button && e.key==='ArrowDown'){e.preventDefault();button.focus();}
    };
  }
  region.onchange=()=>{sides.forEach(clear);draw(true);};
  $('duo-swap').onclick=()=>{
    [current.left,current.right]=[current.right,current.left];
    sides.forEach(clear);
    draw(true);
  };
  $('duo-copy').onclick=async()=>{
    const url=$('duo-link').href;
    let message='Comparison link copied.';
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      message='Copy the address from the comparison link above.';
    }
    if($('duo-link').href===url) $('duo-status').textContent=message;
  };
  window.addEventListener('popstate',restore);
  restore();
  $('duo-loading').hidden=true;
  $('duo-controls').hidden=false;
}
fetch('../data/compare.json').then(response=>{
  if(!response.ok)throw Error();
  return response.json();
}).then(display).catch(()=>{
  $('duo-loading').textContent='Could not load the selectors. Reload to try again. The national example and source links remain available.';
});
