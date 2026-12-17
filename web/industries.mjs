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
    if(push)history.pushState(null,'','?'+params);
    for(const a of document.querySelectorAll(".pair-examples a")){
      const target=new URL(a.href);
      target.searchParams.set("area",area);
      a.href=target.href;
    }
    const rows=sides.map(side=>current[side]);
    sides.forEach(side=>$(side+'-name').textContent=current[side].name+' · '+current[side].code);
    const groups=rows.map(r=>r.areas[area]);
    const margins=groups.map(perHundred);
    const scale=marginScale(margins[0]?.value??0,margins[1]?.value??0);
    result.replaceChildren(node('h2','Net profit per $100 · '+place));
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
      reset.onclick=()=>{region.value='00';draw(true);region.focus();};
      note.append(reset);
      result.append(note);
    }
    rows.forEach((row,i)=>{
      const line=node('div');
      line.className='duo-line';
      const margin=margins[i];
      const heading=node('p',row.name+' · ');
      heading.append(node('strong',margin?price.format(margin.value)+(margin.caution?' (E)':''):'Unavailable'));
      const track=node('div');
      track.className='duo-track';
      track.setAttribute('aria-hidden','true');
      track.style.setProperty('--zero',scale.zero+'%');
      if(margin){
        const bar=node('i');
        bar.style.left=scale.bars[i].start+'%';
        bar.style.width=scale.bars[i].width+'%';
        if(margin.value<0)bar.className='negative';
        track.append(bar);
      }
      line.append(heading,track);
      result.append(line);
    });
    result.append(node('small','Both bars use the same scale. The upright line marks zero.'),
                  node('p',industryGap(...groups)),node('h3','What share earned a profit?'));
    const table=node('table'), head=table.createTHead().insertRow();
    head.append(node('th','Measure'));
    rows.forEach((row,i)=>{
      const cell=node('th');
      cell.scope='col';
      const href='../records/'+row.code+'/'+(groups[i]?'?area='+area:'#financial-profile');
      cell.append(link(row.name,href),node('small',groups[i]?'Open profile':'Open national profile'));
      head.append(cell);
    });
    const body=table.createTBody();
    function line(title,read){
      const tr=body.insertRow(), th=node('th',title);
      th.scope='row';
      tr.append(th);
      for(const group of groups)tr.insertCell().textContent=group?read(group):'Unavailable';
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
        button.onclick=()=>{
          if(current[other]===row)current[other]=current[side];
          current[side]=row;
          clear(side);
          draw(true);
          search.focus();
        };
        li.append(button);list.append(li);
      }
    };
    search.onkeydown=e=>{
      if(e.isComposing)return;
      const button=list.querySelector('button');
      if(e.key==='Escape')clear(side);
      if(button && e.key==='Enter'){e.preventDefault();button.click();}
      if(button && e.key==='ArrowDown'){e.preventDefault();button.focus();}
    };
  }
  region.onchange=()=>draw(true);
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
