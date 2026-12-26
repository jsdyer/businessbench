// Percentages count businesses. Each dollar figure is separately published.
// Never reconstruct a suppressed average from its complement.
export function unpack([n, share, mean, grade, plus, minus]) {
  const surprising = Number.isFinite(share) && Number.isFinite(mean) && (share-50)*mean < 0;
  const peak = Math.max(1,Math.abs(plus?.[0] ?? 0),Math.abs(minus?.[0] ?? 0));
  return {n, share, mean, grade, plus, minus, surprising, peak};
}

export function readView(profiles, fallback, encoded) {
  const [code,region,face] = (encoded || '').split('.');
  const valid = Object.hasOwn(profiles,code) && Object.hasOwn(profiles[code][1],region);
  return valid ? [code,region,face==='full'] : [fallback,'00',false];
}

export function surprises(profiles) {
  const picks=[];
  for (const [code,[,areas]] of Object.entries(profiles)) {
    for (const [region,row] of Object.entries(areas)) {
      const d=unpack(row);
      if (d.surprising && d.plus && d.minus && ![d.grade,d.plus[1],d.minus[1]].includes('E'))
        picks.push([code,region]);
    }
  }
  return picks;
}

const el = id => document.getElementById(id);
const fmt = new Intl.NumberFormat('en-CA');
const amount = n => (n<0?'−':'')+'$'+fmt.format(Math.abs(n));
function node(tag,text,cls='') {
  const n=document.createElement(tag);
  n.textContent=text;
  n.className=cls;
  return n;
}
const quality = grade => grade ? 'Grade '+grade+(grade==='E'?' · Use with caution':'') : 'No grade';
function bar(label,group,peak,cls) {
  const row=node('div','',cls);
  row.append(node('span',label),node('strong',group?amount(group[0]):'Unavailable'));
  if (group) {
    const track=node('div','','book-track');
    track.setAttribute('aria-hidden','true');
    const fill=node('div','');
    fill.style.width=100*Math.abs(group[0])/peak+'%';
    track.append(fill);
    row.append(track,node('small',quality(group[1])));
  }
  return row;
}

export async function mount() {
  const section=el('books');
  const response=await fetch('./data/outcomes.json');
  if (!response.ok) return;
  const {profiles,year,places}=await response.json();
  if (String(year)!==section.dataset.year) return;
  const industries=el('book-industry'), regions=el('book-region');
  let [code,region,open]=readView(profiles,section.dataset.first,new URLSearchParams(location.search).get('books'));
  const examples=section.querySelectorAll('[data-example]');
  const picks=surprises(profiles);
  const ordered=Object.entries(profiles).sort((a,b)=>a[1][0].localeCompare(b[1][0],'en-CA'));
  industries.replaceChildren(...ordered.map(([k,[name]])=>new Option(name+' · '+k,k)));
  function draw(choice) {
    const [name,areas]=profiles[code];
    industries.value=code;
    regions.replaceChildren(...Object.entries(places).filter(([k])=>Object.hasOwn(areas,k)).map(([k,v])=>new Option(v,k)));
    regions.value=region;
    for (const b of examples) b.setAttribute('aria-pressed',String(b.dataset.example===code && region==='00'));
    const d=unpack(areas[region]);
    const known=Number.isFinite(d.mean);
    const share=Number.isFinite(d.share);
    const full=open || !known || !share;
    const scope=places[region]+' · '+year+' · '+fmt.format(d.n)+' businesses';
    const info=node('div','','book-share');
    info.append(node('b',share?fmt.format(d.share)+'%':'Unavailable'),node('span','profitable'));
    if (share) {
      const strip=node('div','','book-strip');
      strip.setAttribute('aria-hidden','true');
      const fill=node('div','');
      fill.style.width=d.share+'%';
      strip.append(fill);
      info.append(strip);
    }
    info.append(node('small',scope));
    el('book-stats').replaceChildren(info);
    el('book-result').replaceChildren();
    el('guess').hidden=full;
    el('book-hide').hidden=!known || !share || !full;
    if (full) {
      const bars=node('div','','book-bars');
      bars.append(bar('Profitable group · mean',d.plus,d.peak,'gain'),bar('Non-profitable group · mean',d.minus,d.peak,'loss'));
      el('book-stats').append(bars);
      const answer=node('div','','book-answer');
      const outcome=!known?'Unavailable':d.mean<0?amount(-d.mean)+' loss':d.mean>0?amount(d.mean)+' profit':'$0';
      answer.append(node('span','Average across all businesses'),node('strong',outcome));
      if (known) answer.append(node('small',quality(d.grade)));
      let detail='Each business counts once in the percentage. The average also depends on how large the profits and losses were.';
      if (d.surprising && d.share>50) detail='Most reported a profit. The losses in the other group were large enough to pull the average below zero.';
      if (d.surprising && d.share<50) detail='Fewer than half reported a profit. The profits were large enough to pull the average above zero.';
      if (!d.plus || !d.minus) detail+=' A missing group figure stays unavailable.';
      else detail+=' Bar lengths compare the sizes of the two group averages on one scale.';
      if (choice && known) detail=(+choice===Math.sign(d.mean)?'You got it. ':'')+detail;
      el('book-result').append(answer,node('p',detail));
    }
    el('book-keys').textContent=name+' · NAICS '+code+' · '+scope+'. Use area '+region+' and incorporation status 3.';
    el('book-profile').href='./records/'+code+'/?area='+region;
    el('book-profile').textContent='Open '+name+' →';
    el('book-link').href='?books='+code+'.'+region+'.'+(full?'full':'guess')+'#books';
    el('book-random').hidden=!picks.some(([c,r])=>code!==c || region!==r);
  }
  function apply(choice) {
    draw(choice);
    history.replaceState(null,'',el('book-link').href);
  }
  function pick(c,r) {
    code=c;
    region=r;
    open=false;
    apply();
  }
  industries.onchange=()=>pick(industries.value,'00');
  regions.onchange=()=>pick(code,regions.value);
  for(const b of examples) b.onclick=()=>pick(b.dataset.example,'00');
  el('book-random').onclick=()=>{
    const candidates=picks.filter(([c,r])=>code!==c || region!==r);
    if (candidates.length) pick(...candidates[Math.floor(Math.random()*candidates.length)]);
  };
  el('book-hide').onclick=()=>{pick(code,region);el('guess').querySelector('button').focus();};
  for(const b of el('guess').querySelectorAll('button')) b.onclick=()=>{
    open=true;
    apply(b.dataset.sign);
    el('book-hide').focus({preventScroll:true});
    if (el('book-result').getBoundingClientRect().bottom>innerHeight)
      el('book-stats').scrollIntoView({block:'start'});
  };
  draw();
  el('book-tools').hidden=false;
  el('book-fallback').hidden=true;
  if (location.hash==='#books') section.scrollIntoView();
}
