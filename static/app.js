'use strict';
const $ = id => document.getElementById(id);
const form = $('filters');
const options = JSON.parse($('options').textContent);
const active = () => options[$('cycle').value];
const selected = {seat: [], city: [], branch: []};
const labels = {seat:'code', city:'city', branch:'branch'};
const allLabels = {city:'All cities', branch:'All branches'};
const ALL = 'All';
const pageSize = 10;
let rows = [], page = 0, revision = 0;
const node = (tag, text, cls='') => {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  return el;
};

// Keep the seat reference independent of the five search fields.
$('info').onclick = () => $('sources').showModal();
for (const button of document.querySelectorAll('.close')) {
  button.onclick = () => button.closest('dialog').close();
}
function filterGuide(){
  const text = $('lookup').value.trim().toLowerCase();
  $('intro').hidden = Boolean(text);
  let count = 0;
  document.querySelectorAll('.code-section').forEach((section,index)=>{
    let matches = 0;
    for (const row of section.querySelectorAll('.definition')){
      const words = [...row.querySelectorAll('dt,dd,small')].map(el=>el.textContent).join(' ').toLowerCase();
      row.hidden = !words.includes(text);
      if(!row.hidden) matches++;
    }
    section.hidden = !matches;
    section.open = text ? !!matches : index === 0;
    count += matches;
  });
  $('lookupStatus').textContent = count ? count+' matching '+(count===1?'code':'codes') : 'No matching code. Try a shorter term.';
  $('lookupStatus').hidden = !text;
  $('guide').scrollTop = 0;
}
$('lookup').oninput = filterGuide;
$('help').onclick = () => {
  $('lookup').value = '';
  filterGuide();
  $('guide').showModal();
  $('guide').scrollTop = 0;
};

function control(text, description, handler){
  const button = node('button', text);
  button.type = 'button';
  button.title = description;
  button.setAttribute('aria-label',description);
  button.onclick = handler;
  return button;
}
function refresh(key){
  const values = selected[key];
  const select = $(key);
  const ranked = key !== 'seat';
  const limit = Number(select.dataset.limit);
  const all = ranked && values[0] === ALL;
  const full = values.length >= limit;
  const hint = full ? limit+' selected · limit reached' : !ranked ? 'Add a code…' :
    (values.length && !all ? 'Add another ' : 'Choose a ') + labels[key]+'…';
  select.replaceChildren(new Option(hint,''));
  const report = active();
  if (report) {
    if (ranked && !all) select.add(new Option(ALL, ALL));
    for(const value of report[key]){
      if(values.includes(value)) continue;
      const option = new Option(value,value);
      option.disabled = full;
      select.add(option);
    }
  }
  select.required = !values.length;
  select.disabled = !report || select.options.length === 1 || (!ranked && full);
  const container = $(key==='seat' ? 'codes' : key+'Order');
  container.replaceChildren();
  $(key+'Count').textContent = all ? ALL : values.length+' / '+limit;
  if(!ranked){
    $('seatTip').textContent = full ? 'Remove a code to add another.' :
      'Choose 1–'+limit+' codes that apply to you.';
  } else {
    $(key+'Hint').textContent = all ? 'Choose a specific '+labels[key]+' to replace All.' :
      full ? 'Remove a choice to add another, or choose All.' :
      'Select 1–'+limit+' in order of preference or choose All.';
  }
  values.forEach((name,i)=>{
    const remove = () => {
      values.splice(i,1);
      refresh(key);
      changed();
      select.focus();
      $('announce').textContent = 'Removed '+name;
    };
    if(key==='seat'){
      const button = control(name+' ×','Remove '+name,remove);
      button.className='chip';
      container.append(button);
      return;
    }
    const item=node('li','');
    if (all) {
      item.append(node('span',allLabels[key],'choice-name'),control('×','Remove '+allLabels[key],remove));
      container.append(item);
      return;
    }
    const move = delta => {
      const next = i+delta;
      if(next<0 || next>=values.length) return;
      [values[i],values[next]] = [values[next],values[i]];
      refresh(key);
      changed();
      const buttons = container.children[next].querySelectorAll('button');
      const target = buttons[delta<0?0:1];
      (target.disabled ? buttons[delta<0?1:0] : target).focus();
      $('announce').textContent=name+' moved to position '+(next+1);
    };
    const up=control('↑','Move '+name+' up',()=>move(-1));
    const down=control('↓','Move '+name+' down',()=>move(1));
    up.disabled=i===0;
    down.disabled=i===values.length-1;
    item.append(node('span',i+1,'rank'),node('span',name,'choice-name'),up,down,
                control('×','Remove '+name,remove));
    container.append(item);
  });
}
function updateCycle(){
  const report = active();
  for(const key of Object.keys(selected)){
    selected[key] = report ? selected[key].filter(v=>v===ALL || report[key].includes(v)) : [];
    refresh(key);
  }
  changed();
}
$('cycle').onchange = updateCycle;
$('score').oninput = changed;
for(const key of Object.keys(selected)){
  const select = $(key);
  select.onchange = () => {
    const value = select.value;
    const values = selected[key];
    if (!value || !active()) return;
    if (key!=='seat' && value===ALL) {
      selected[key]=[ALL];
      $('announce').textContent=allLabels[key]+' selected';
    } else if (active()[key].includes(value) && !values.includes(value)) {
      if (values[0]===ALL) values.length=0;
      if (values.length<Number(select.dataset.limit)) {
        values.push(value);
        $('announce').textContent = key==='seat' ? 'Added '+value : value+', preference '+values.length;
      }
    }
    refresh(key);
    changed();
  };
}

function render(){
  const start=page*pageSize;
  $('list').replaceChildren();
  $('records').hidden=!rows.length;
  $('empty').hidden=!!rows.length;
  let city = '';
  for(const r of rows.slice(start,start+pageSize)){
    if(r.city_preference && city!==r.city){
      city=r.city;
      const group=node('div','','city-title');
      group.append(node('span',r.city_preference,'rank'),node('strong',city));
      $('list').append(group);
    }
    const item=node('div','','row');
    const a=node('div','');
    const meta=node('div','','college-meta');
    meta.append(node('span','College code '+r.institute_code,'college-code'));
    if(!r.city_preference) meta.append(node('span',r.city,'city-name'));
    const branchLabel=r.branch_preference ? 'Branch '+r.branch_preference+' · ' : '';
    a.append(meta,node('strong',r.institute),node('div',branchLabel+r.branch,'branch'));
    const d=node('details','');
    d.append(node('summary','Choice code '+r.choice_code), node('small',r.pool+' · '+(r.university||'University unspecified')+' · Merit no. '+r.merit));
    a.append(d);
    const b=node('div','');
    b.append(node('span',r.seat,'badge'),node('small','Stage '+r.stage));
    const c=node('div','');
    c.append(node('strong',r.percentile,'num'),node('small','+'+r.margin));
    const link=node('a','p. '+r.page);
    link.href='/source/'+encodeURIComponent(r.source)+'#page='+r.page;
    link.target='_blank';link.rel='noopener';
    item.append(a,b,c,link);
    $('list').append(item);
  }
  $('range').textContent=rows.length?(start+1)+'–'+Math.min(start+pageSize,rows.length)+' of '+rows.length+' records':'0 records';
  $('prev').disabled=!page;$('next').disabled=start+pageSize>=rows.length;
  $('export').disabled=!rows.length;
}
function changed(){
  revision++; rows=[];page=0;render();
  $('heading').textContent='Matching cutoffs';
  $('status').textContent='';
  const ready=active() && $('score').value.trim() && Object.values(selected).every(list=>list.length);
  $('prompt').textContent=ready ? 'Ready to search' : !active() ?
    'Start with your percentile and CAP round' : 'Complete your preferences';
  $('explain').textContent=ready ? 'Select Find cutoffs to compare your percentile with this round.' :
    !active() ? 'Then choose a seat type and your city and branch preferences.' :
    'Pick up to 6 cities and 12 branches, or choose All in either list. Use the arrows to change the order.';
  $('writer').textContent='';$('applied').replaceChildren();
}
async function search(){
  changed();
  const ticket=revision;
  const data=new FormData(form);
  for(const [key, values] of Object.entries(selected)) values.forEach(v=>data.append(key,v));
  $('prompt').textContent='Checking matching records…';
  $('explain').textContent='';
  try{
    const resp=await fetch('/search',{method:'POST',body:data});
    const result=await resp.json();
    if(ticket!==revision)return;
    if(!resp.ok)throw Error(result.error||'Could not run search.');
    rows=result.rows;
    const count=new Set(rows.map(r=>r.institute_code)).size;
    $('heading').textContent=count+(count===1?' institute':' institutes')+' · '+rows.length+(rows.length===1?' cutoff':' cutoffs');
    $('status').textContent=result.summary;
    $('writer').textContent='Summary by '+result.writer;
    const scope = ['city','branch'].filter(k=>selected[k][0]===ALL).map(k=>allLabels[k]);
    for(const title of [data.get('cycle'), '≤ '+data.get('score'),...selected.seat,...scope]){
      $('applied').append(node('span',title,'tag'));
    }
    if(!rows.length){
      $('prompt').textContent='No matching cutoffs';
      $('explain').textContent='Try another round or add a city or branch. A missing cutoff does not establish ineligibility.';
    }
    render();
  }catch(e){
    if(ticket!==revision)return;
    $('prompt').textContent='Could not complete the search';
    $('status').textContent=e.message;
  }
}
form.onsubmit=e=>{e.preventDefault();search()};
form.onreset=e=>{
  e.preventDefault();
  $('score').value='';
  $('cycle').value='';
  updateCycle();
  $('announce').textContent='Filters reset';
  $('score').focus();
};
function move(n){page+=n;render();$('heading').scrollIntoView({block:'start'})}
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);
$('export').onclick=()=>{
  const keys=Object.keys(rows[0]).filter(k=>!['scaled','similarity'].includes(k));
  const quote=v=>'"'+String(v??'').replace(/^([=+@-])/,"'$1").replaceAll('"','""')+'"';
  const text=[keys.join(','),...rows.map(r=>keys.map(k=>quote(r[k])).join(','))].join('\r\n');
  const url=URL.createObjectURL(new Blob(['\uFEFF'+text],{type:'text/csv;charset=utf-8'}));
  const link=node('a','');link.href=url;link.download='MahaCAP-cutoffs.csv';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
updateCycle();
