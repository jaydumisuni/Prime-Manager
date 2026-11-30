'use strict';
const $=s=>document.querySelector(s);
const pages=['Overview','Workloads','Processes','Services','Compute','Hardware','Accessories','Storage','Network','Automation','Power','Diagnostics','Logs & Audit'];
const esc=v=>String(v??'Unavailable').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const show=v=>v===null||v===undefined?'Unavailable':typeof v==='object'?JSON.stringify(v):String(v);
let view=null,page='Overview',query='',selected=null,sort=null,ascending=true,offset=0,paused=false,pending=false,theme='dark';
const PAGE_SIZE=80,columnsByPage=new Map(),collapsed=new Set(),deepOffsets=new Map();
let selectionSnapshot=null;
const hidden=()=>columnsByPage.get(page)??new Set();
function request(){
 if(paused||pending)return;
 pending=true;$('#refresh').disabled=true;
 try{window.webkit.messageHandlers.manager.postMessage('refresh');}
 catch{pending=false;$('#refresh').disabled=false;$('#online').textContent='RUNTIME UNAVAILABLE';}
}
function nav(){
 $('#nav').innerHTML=pages.map(n=>'<button data-page="'+esc(n)+'" '+(page===n?'class="active" aria-current="page"':'')+'><svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+esc(icons[n])+'"/></svg>'+esc(n)+'</button>').join('');
 $('#nav').querySelectorAll('button').forEach(b=>b.onclick=()=>{page=b.dataset.page;query='';sort=null;offset=0;selected=null;selectionSnapshot=null;deepOffsets.clear();render();$('#nav button.active')?.focus();});
}
function metric(m){return '<div class="glass metric"><label>'+esc(m.label)+'</label><div class="value '+(m.state==='UNAVAILABLE'?'muted':'accent')+'">'+esc(show(m.value))+'</div><small>'+esc(m.note??(m.state==='UNAVAILABLE'?'No source reading':'Source reported'))+'</small></div>';}
function sourcePanel(){
 const s=view.source;
 return '<div class="glass panel source-summary"><div class="panel-title">Prime source</div><div class="summary-row"><span>Interface</span><span>'+esc(s.version??'Unavailable')+'</span></div><div class="summary-row"><span>Host</span><span>'+esc(s.host?.id)+'</span></div><div class="summary-row"><span>Generation</span><span>'+esc(s.host?.generation)+'</span></div><div class="summary-row"><span>Generation state</span><span>'+esc(s.generation?.state)+'</span></div><div class="summary-row"><span>Core health</span><span>'+esc(s.health)+'</span></div><div class="summary-row"><span>Refresh receipt</span><span>'+esc(view.receivedAt)+'</span></div><div class="notice">'+esc(s.transport?.socket)+' · '+esc(s.reason??'Source observations are independent, not a single machine snapshot')+'</div></div>';
}
function currentRows(d){
 let rows=d.rows.filter(r=>r.cells.some(c=>show(c.value).toLowerCase().includes(query.toLowerCase()))||r.group?.toLowerCase().includes(query.toLowerCase()));
 if(sort!==null)rows=rows.map((r,i)=>({r,i})).sort((a,b)=>{
  const x=a.r.cells[sort]?.value,y=b.r.cells[sort]?.value;
  if(x==null||y==null)return x==null&&y==null?a.i-b.i:x==null?1:-1;
  return show(x).localeCompare(show(y),undefined,{numeric:true})*(ascending?1:-1)||a.i-b.i;
 }).map(x=>x.r);
 return rows;
}
function table(d){
 const cols=d.columns.map((name,index)=>({name,index})).filter(c=>!hidden().has(c.index));
 const rows=currentRows(d);
 const groups=d.groups?.filter(g=>!query||g.toLowerCase().includes(query.toLowerCase())||rows.some(r=>r.group===g))??null;
 const entries=groups?groups.flatMap(g=>[{group:g},...(!collapsed.has(g)?rows.filter(r=>r.group===g):[])]):rows;
 offset=Math.min(offset,Math.max(0,Math.floor((entries.length-1)/PAGE_SIZE)*PAGE_SIZE));
 const slice=entries.slice(offset,offset+PAGE_SIZE);
 const header=cols.map(c=>'<th scope="col" aria-sort="'+(sort===c.index?(ascending?'ascending':'descending'):'none')+'"><button data-sort="'+c.index+'">'+esc(c.name)+'</button></th>').join('');
 const body=slice.map((r,i)=>r.cells?'<tr class="'+(selected===r.id?'selected':'')+'">'+cols.map((c,j)=>'<td>'+(!j?'<button class="row-select" data-row="'+i+'">'+esc(show(r.cells[c.index]?.value))+'</button>':esc(show(r.cells[c.index]?.value)))+'</td>').join('')+'</tr>':'<tr class="device-class"><td colspan="'+cols.length+'"><button class="tree-toggle" data-group="'+i+'" aria-expanded="'+!collapsed.has(r.group)+'">'+(collapsed.has(r.group)?'▸':'▾')+' '+esc(r.group)+'</button></td></tr>').join('');
 $('#inventory').innerHTML='<table><thead><tr>'+header+'</tr></thead><tbody>'+(body||'<tr><td colspan="'+cols.length+'">'+esc(d.state==='UNAVAILABLE'?'Source inventory unavailable':query?'No matching reported entries':'No entries reported; coverage may be partial')+'</td></tr>')+'</tbody></table>';
 $('#count').textContent=(entries.length?offset+1:0)+'–'+Math.min(offset+PAGE_SIZE,entries.length)+' of '+entries.length+' reported entries';
 $('#prev').disabled=offset===0;$('#next').disabled=offset+PAGE_SIZE>=entries.length;
 $('#prev').onclick=()=>{offset=Math.max(0,offset-PAGE_SIZE);table(d);};
 $('#next').onclick=()=>{offset+=PAGE_SIZE;table(d);};
 $('#inventory').querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>{const i=Number(b.dataset.sort);ascending=sort===i?!ascending:true;sort=i;offset=0;table(d);$('#inventory [data-sort="'+i+'"]')?.focus();});
 $('#inventory').querySelectorAll('[data-row]').forEach(b=>b.onclick=()=>{selected=slice[Number(b.dataset.row)].id;selectionSnapshot={...slice[Number(b.dataset.row)],receipt:view.receivedAt};deepOffsets.clear();table(d);inspector(d);$('#inventory [data-row="'+b.dataset.row+'"]')?.focus();});
 $('#inventory').querySelectorAll('[data-group]').forEach(b=>b.onclick=()=>{const group=slice[Number(b.dataset.group)].group;collapsed.has(group)?collapsed.delete(group):collapsed.add(group);table(d);$('#inventory [data-group="'+b.dataset.group+'"]')?.focus();});
}
function deepTable(x,i){
 const offset=Math.min(deepOffsets.get(x.title)??0,Math.max(0,Math.floor((x.rows.length-1)/PAGE_SIZE)*PAGE_SIZE));
 deepOffsets.set(x.title,offset);
 return '<div class="table-scroll"><table><thead><tr>'+x.columns.map(c=>'<th scope="col">'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
 x.rows.slice(offset,offset+PAGE_SIZE).map(r=>'<tr>'+x.columns.map(c=>'<td>'+esc(show(r.values[c]))+'</td>').join('')+'</tr>').join('')+
 '</tbody></table></div><div class="pagination"><button data-deep-prev="'+i+'" '+(!offset?'disabled':'')+'>Previous</button><span class="muted">'+(x.rows.length?offset+1:0)+'–'+Math.min(offset+PAGE_SIZE,x.rows.length)+' of '+x.rows.length+'</span><button data-deep-next="'+i+'" '+(offset+PAGE_SIZE>=x.rows.length?'disabled':'')+'>Next</button></div>';
}
function inspector(d){
 const r=d.rows.find(r=>r.id===selected);
 const tombstone=!r&&selected&&selectionSnapshot;
 const props=r?Object.entries(r.detail):tombstone?Object.entries(selectionSnapshot.detail):d.inspector.map(name=>[name,null]);
 const rowDeep=r?.deep??[];
 const deep=[...d.deep.filter(x=>!rowDeep.some(y=>y.title===x.title)),...rowDeep];
 $('#inspect').innerHTML='<h3><span class="muted">INSPECT / </span>'+esc(r?show(r.cells[0]?.value??r.id):selected?'Target no longer reported':'Select an entry')+'</h3>'+
 (tombstone?'<p class="warn">Historical selection — no current source observation</p>':'')+
 '<dl class="properties">'+props.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(show(v))+'</dd>').join('')+'</dl>'+
 '<div class="actions">'+d.actions.map(a=>'<button disabled title="'+esc(a.reason)+'">'+esc(a.label)+'</button>').join('')+'</div>'+
 '<p class="notice">Only source-supported operations may be enabled. No machine action route is connected.</p>'+
 (r||tombstone?'<button id="copy-detail">Copy details</button><span id="copy-status" class="muted" role="status"></span>':'')+
 (deep.length?'<div class="deep-list"><h3>Deep inspection &amp; control</h3>'+deep.map((x,i)=>'<details><summary>'+esc(x.title)+' — '+esc(x.state)+'</summary><span>'+esc(x.reason)+'</span>'+
 (x.facts?'<dl class="properties">'+Object.entries(x.facts).map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(show(v))+'</dd>').join('')+'</dl>':'')+
 (x.rows?deepTable(x,i):'')+'</details>').join('')+'</div>':'');
 if($('#copy-detail'))$('#copy-detail').onclick=()=>{
  const text=['Prime Manager '+(tombstone?'historical selection':'source-reported selection'), 'Host: '+show(view.source.host?.id),
   'Generation: '+show(view.source.host?.generation),'Display receipt: '+(tombstone?selectionSnapshot.receipt:view.receivedAt),...props.map(([k,v])=>k+': '+show(v))].join('\n');
  try{window.webkit.messageHandlers.manager.postMessage('copy:'+text);}catch{window.managerCopyResult(false);}
 };
 for(const b of $('#inspect').querySelectorAll('[data-deep-prev],[data-deep-next]'))b.onclick=()=>{
  const i=Number(b.dataset.deepPrev??b.dataset.deepNext),x=deep[i],delta=b.dataset.deepPrev!==undefined?-PAGE_SIZE:PAGE_SIZE;
  deepOffsets.set(x.title,(deepOffsets.get(x.title)??0)+delta);
  const open=[...$('#inspect').querySelectorAll('details[open] summary')].map(e=>e.textContent);
  const selector=b.dataset.deepPrev!==undefined?'[data-deep-prev="'+i+'"]':'[data-deep-next="'+i+'"]';
  inspector(d);for(const el of $('#inspect').querySelectorAll('details'))if(open.includes(el.querySelector('summary').textContent))el.open=true;
  const target=$('#inspect '+selector);if(target&&!target.disabled)target.focus();else target?.closest('details')?.querySelector('summary')?.focus();
 };
}
window.managerCopyResult=function(ok){if($('#copy-status'))$('#copy-status').textContent=ok?' Copied':' Copy unavailable';};

function render(){
 nav();
 if(!view)return;
 const d=view.pages[page];
 if(!d)return;
 const s=view.source;
 $('#online').textContent=paused?'PAUSED':s.state==='CONNECTED'?'CORE CONNECTED':'CORE UNAVAILABLE';$('#online').classList.toggle('off',paused||s.state!=='CONNECTED');
 const all=page==='Overview'?view.overview:d.metrics;
 $('#main').innerHTML=(page==='Overview'?'':'<div class="page-title"><h1>'+esc(page)+'</h1><span class="muted">'+esc(d.state)+'</span></div>')+
 '<div class="'+(page==='Overview'?'metrics':'subgrid')+'">'+all.map(metric).join('')+'</div>'+
 (page==='Overview'?'<div class="graphs">'+view.history.map(g=>'<div class="glass graph"><div class="panel-title">'+esc(g.label)+'</div><div class="unavailable">No history supplied</div></div>').join('')+'</div>':'')+
 '<div class="glass" id="notice" role="status">'+esc(paused?'Display paused · ': '')+esc(d.note)+'</div>'+
 '<div class="split"><section class="glass panel"><div class="toolbar"><span class="panel-title">'+esc(page==='Overview'?'Workload inventory':page+' inventory')+'</span><span class="spacer"></span><input id="search" type="search" placeholder="Search inventory…" aria-label="Search inventory"><details class="column-picker"><summary>Columns</summary>'+d.columns.map((n,i)=>'<label><input type="checkbox" data-column="'+i+'" '+(hidden().has(i)?'':'checked')+'>'+esc(n)+'</label>').join('')+'</details></div><div id="inventory" class="table-scroll"></div><div class="pagination"><button id="prev" aria-label="Previous rows">Previous</button><span id="count" class="muted"></span><button id="next" aria-label="Next rows">Next</button></div></section><section id="inspect" class="glass panel inspector"></section></div>'+
 (page==='Overview'?'<div class="bottom">'+sourcePanel()+'<div class="glass panel"><div class="panel-title">Services &amp; automation</div><p class="muted">Live supervision unavailable</p></div><div class="glass panel"><div class="panel-title">Resource consumers</div><p class="muted">No workload accounting source</p></div></div>':'')+
 '<footer class="glass footer"><span>'+esc(s.host?.architecture)+'</span><span>Prime Core '+esc(s.version)+'</span><span class="spacer"></span><span>'+esc(paused?'Paused · '+view.receivedAt:'Receipt '+view.receivedAt)+'</span></footer>';
 $('#search').value=query;$('#search').oninput=e=>{query=e.target.value;offset=0;table(d);};
 $('.column-picker').querySelectorAll('input').forEach(b=>b.onchange=()=>{
  const n=Number(b.dataset.column),set=new Set(hidden());
  if(b.checked)set.delete(n);else if(set.size<d.columns.length-1)set.add(n);else {b.checked=true;return;}
  columnsByPage.set(page,set);table(d);
 });
 table(d);inspector(d);
}
window.managerReceive=function(payload){
 pending=false;$('#refresh').disabled=paused;
 if(paused)return;
 if(!payload||payload.schema!=='manager.desktop.view.v1'){$('#online').textContent='READER ERROR';$('#online').classList.add('off');view=null;$('#main').innerHTML='<div class="glass panel" role="status">Prime reader unavailable. Refresh to retry.</div>';return;}
 if(view)for(const n of pages){
  if(JSON.stringify(view.pages[n]?.columns)!==JSON.stringify(payload.pages[n]?.columns)){
   columnsByPage.delete(n);if(page===n){sort=null;offset=0;selected=null;selectionSnapshot=null;deepOffsets.clear();}
  }
 }
 if(view?.source.host?.id!==payload.source.host?.id||view?.source.host?.generation!==payload.source.host?.generation){selected=null;selectionSnapshot=null;deepOffsets.clear();}
 if(selected){const current=payload.pages[page]?.rows.find(r=>r.id===selected);if(current)selectionSnapshot={...current,receipt:payload.receivedAt};}
 // Preserve keyboard focus and ongoing search while refreshing.
 const active=document.activeElement;
 const id=active?.id,navPage=active?.dataset?.page,sortKey=active?.dataset?.sort,column=active?.dataset?.column;
 const rowFocused=active?.classList.contains('row-select');
 const openDeep=[...document.querySelectorAll('.deep-list details[open] summary')].map(x=>x.textContent);
 const columnsOpen=$('.column-picker')?.open??false;
 const scroll=$('#inventory')?.scrollTop??0;
 const start=id==='search'?active.selectionStart:null;
 view=payload;render();
 if(id==='search'){$('#search')?.focus();if(start!==null)try{$('#search').setSelectionRange(start,start);}catch{}}
 else if(navPage)$('#nav button.active')?.focus();
 else if(sortKey!==undefined)$('#inventory [data-sort="'+sortKey+'"]')?.focus();
 else if(column!==undefined){$('.column-picker').open=true;$('.column-picker [data-column="'+column+'"]')?.focus();}
 else if(rowFocused)$('#inventory tr.selected .row-select')?.focus();
 if(columnsOpen&&$('.column-picker'))$('.column-picker').open=true;
 for(const el of document.querySelectorAll('.deep-list details'))if(openDeep.includes(el.querySelector('summary').textContent))el.open=true;
 if($('#inventory'))$('#inventory').scrollTop=scroll;
};
$('#theme').onclick=()=>{theme=theme==='dark'?'light':'dark';document.documentElement.dataset.theme=theme;$('#theme').textContent=theme==='dark'?'Light':'Dark';};
$('#pause').onclick=()=>{paused=!paused;$('#pause').setAttribute('aria-pressed',String(paused));$('#pause').textContent=paused?'Resume display':'Pause display';$('#refresh').disabled=paused||pending;render();if(!paused)request();};
$('#refresh').onclick=request;
nav();request();
setInterval(()=>{if(!view||view.source.state==='CONNECTED'||Date.now()-Date.parse(view.receivedAt)>=30000)request();},5000);
