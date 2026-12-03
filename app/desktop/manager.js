'use strict';
const $=s=>document.querySelector(s);
const pages=['Overview','Workloads','Processes','Services','Compute','Hardware','Accessories','Storage','Network','Automation','Power','Diagnostics','Logs & Audit'];
const esc=v=>String(v??'Unavailable').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
// Keep directional controls visible as code points rather than allowing a
// source label to visually reorder adjacent values.
const displayString=v=>String(v).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/gu,c=>'\\u'+c.codePointAt(0).toString(16).padStart(4,'0'));
const show=v=>v===null||v===undefined?'Unavailable':displayString(typeof v==='object'?JSON.stringify(v):v);
let view=null,page='Overview',query='',selected=null,sort=null,ascending=true,offset=0,paused=false,pending=false,theme='dark';
const PAGE_SIZE=80,columnsByPage=new Map(),collapsed=new Set(),deepOffsets=new Map();
let selectionSnapshot=null,nativePending=false,nativeReply=null,nativeDetails=new Map(),operationLog=[];
const nativeHistory=new Map();
let nativeSourceIdentity=null,nativeLastClock=null;
const nativeMode=()=>view?.source.transport?.kind==="LINUX_NATIVE";
const sourceIdentity=v=>JSON.stringify([v?.source?.host?.id,v?.source?.host?.generation,v?.source?.transport?.kind,v?.source?.transport?.socket,v?.clientInstance]);
const hidden=()=>columnsByPage.get(page)??new Set();
function request(){
 if(paused||pending||nativePending)return;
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
 if(nativeMode())return '<div class="glass panel source-summary"><div class="panel-title">Native Linux source</div>'+Object.entries({Host:s.hostname,OS:s.os,Kernel:s.kernel,Architecture:s.host?.architecture,'Boot identity':s.host?.generation,'Uptime (s)':s.uptime,'Refresh receipt':view.receivedAt}).map(([k,v])=>'<div class="summary-row"><span>'+esc(k)+'</span><span>'+esc(show(v))+'</span></div>').join('')+'</div>';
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
 const focusEntry=i=>{
  if(i<0||i>=entries.length)return;
  offset=Math.floor(i/PAGE_SIZE)*PAGE_SIZE;
  table(d);
  const button=$('#inventory [data-row="'+(i-offset)+'"], #inventory [data-group="'+(i-offset)+'"]');
  button?.focus();button?.scrollIntoView({block:'nearest'});
 };
 const header=cols.map(c=>'<th scope="col" aria-sort="'+(sort===c.index?(ascending?'ascending':'descending'):'none')+'"><button data-sort="'+c.index+'">'+esc(c.name)+'</button></th>').join('');
 const body=slice.map((r,i)=>r.cells?'<tr data-identity="'+esc(r.id)+'" aria-rowindex="'+(offset+i+2)+'" class="'+(selected===r.id?'selected':'')+'">'+cols.map((c,j)=>'<td>'+(!j?'<button class="row-select" aria-pressed="'+(selected===r.id)+'" data-row="'+i+'">'+esc(show(r.cells[c.index]?.value))+'</button>':esc(show(r.cells[c.index]?.value)))+'</td>').join('')+'</tr>':'<tr aria-rowindex="'+(offset+i+2)+'" class="device-class"><td colspan="'+cols.length+'"><button class="tree-toggle" data-group="'+i+'" aria-expanded="'+!collapsed.has(r.group)+'">'+(collapsed.has(r.group)?'▸':'▾')+' '+esc(r.group)+'</button></td></tr>').join('');
 $('#inventory').innerHTML='<table aria-label="'+esc(page+' inventory')+'" aria-rowcount="'+(entries.length+1)+'"><thead><tr>'+header+'</tr></thead><tbody>'+(body||'<tr><td colspan="'+cols.length+'">'+esc(d.state==='UNAVAILABLE'?'Source inventory unavailable':query?'No matching reported entries':'No entries reported; coverage may be partial')+'</td></tr>')+'</tbody></table>';
 $('#count').textContent=(entries.length?offset+1:0)+'–'+Math.min(offset+PAGE_SIZE,entries.length)+' of '+entries.length+' reported entries';
 $('#prev').disabled=offset===0;$('#next').disabled=offset+PAGE_SIZE>=entries.length;
 $('#prev').onclick=()=>{offset=Math.max(0,offset-PAGE_SIZE);table(d);};
 $('#next').onclick=()=>{offset+=PAGE_SIZE;table(d);};
 $('#inventory').querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>{const i=Number(b.dataset.sort);ascending=sort===i?!ascending:true;sort=i;offset=0;table(d);$('#inventory [data-sort="'+i+'"]')?.focus();});
 $('#inventory').querySelectorAll('[data-row]').forEach(b=>b.onclick=()=>{selected=slice[Number(b.dataset.row)].id;selectionSnapshot={...slice[Number(b.dataset.row)],receipt:view.receivedAt};deepOffsets.clear();table(d);inspector(d);$('#inventory [data-row="'+b.dataset.row+'"]')?.focus();});
 $('#inventory').querySelectorAll('[data-group]').forEach(b=>b.onclick=()=>{const group=slice[Number(b.dataset.group)].group;collapsed.has(group)?collapsed.delete(group):collapsed.add(group);table(d);$('#inventory [data-group="'+b.dataset.group+'"]')?.focus();});
 // Page-window virtualization: at most PAGE_SIZE rows exist in the DOM.
 // All entries are reachable with arrows, PageUp/Down and Home/End.
 $('#inventory').onkeydown=e=>{
  const index=e.target.dataset.row??e.target.dataset.group;
  if(index===undefined||e.altKey||e.ctrlKey||e.metaKey)return;
  const i=offset+Number(index),moves={ArrowUp:i-1,ArrowDown:i+1,PageUp:i-PAGE_SIZE,PageDown:i+PAGE_SIZE,Home:0,End:entries.length-1};
  if(!Object.hasOwn(moves,e.key))return;
  e.preventDefault();focusEntry(Math.max(0,Math.min(entries.length-1,moves[e.key])));
 };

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
 const rowDeep=[...new Map([...(r?.deep??[]),...(r?.nativeTarget?nativeDetails.get(r.nativeTarget)??[]:[])].map(x=>[x.title,x])).values()];
 const deep=[...d.deep.filter(x=>!rowDeep.some(y=>y.title===x.title)),...rowDeep];
 $('#inspect').innerHTML='<h3><span class="muted">INSPECT / </span>'+esc(r?show(r.cells[0]?.value??r.id):selected?'Target no longer reported':'Select an entry')+'</h3>'+
 (tombstone?'<p class="warn">Historical selection — no current source observation</p>':'')+
 '<dl class="properties">'+props.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(show(v))+'</dd>').join('')+'</dl>'+
 '<div class="actions">'+d.actions.map(a=>'<button disabled title="'+esc(a.reason)+'">'+esc(a.label)+'</button>').join('')+'</div>'+
 '<p class="notice">'+(nativeMode()?'Native typed operations; OS restrictions apply.':'Only source-supported operations may be enabled. No machine action route is connected.')+'</p>'+
 (nativeMode()&&r?.nativeTarget?'<div class="actions">'+(r.nativeKind==='device'?[['detail','Inspect device']]:r.nativeKind==='activation'?[['detail','Inspect trigger'],['start-activation','Start trigger'],['stop-activation','Stop trigger'],['enable-activation','Enable startup'],['disable-activation','Disable startup']]:r.nativeKind==='workload'?[['detail','Inspect workload'],['stop-service','Stop workload'],['restart-service','Restart workload'],...(r.freezer?[['freeze-service','Suspend workload'],['thaw-service','Resume workload']]:[])]:r.nativeKind==='service'?[['detail','Inspect service'],['start-service','Start'],['stop-service','Stop'],['restart-service','Restart'],['enable-service','Enable startup'],['disable-service','Disable startup'],...(r.freezer?[['freeze-service','Suspend workload'],['thaw-service','Resume workload']]:[])]:[['detail','Deep inspection'],['terminate','End task'],['force-stop','Force stop'],['terminate-tree','End captured tree'],['suspend','Suspend'],['resume','Resume']]).map(([op,label])=>'<button data-native="'+op+'" '+(paused||pending||nativePending||(op!=='detail'&&r.nativeKind==='process'&&!r.nativeRevision)?'disabled':'')+'>'+label+'</button>').join('')+'</div><p role="status">'+esc(nativeReply&&(nativeReply.target===r.nativeTarget||!nativeReply.target)?(nativeReply.result??nativeReply.state??'')+' · '+(nativeReply.reason??'')+(nativeReply.readback!=null?' · Readback: '+nativeReply.readback:''):'')+'</p>':'')+
 (nativeMode()&&r?.nativeTarget?.startsWith('process:')&&!r.nativeRevision?'<p class="notice">Process action preconditions unavailable; live observation remains available.</p>':'')+
 (nativeMode()&&r?.nativeTarget?.startsWith('process:')&&r.nativeRevision?'<div class="deep-list"><h3>Process scheduling (leader thread)</h3><label for="process-nice">Nice (-20 to 19)</label><input id="process-nice" maxlength="3"><button data-native="set-priority" '+(paused||pending||nativePending?'disabled':'')+'>Apply priority</button><label for="process-cpus">CPU list or ranges</label><input id="process-cpus" maxlength="256"><button data-native="set-affinity" '+(paused||pending||nativePending?'disabled':'')+'>Apply affinity</button><p class="notice">Linux numeric thread setters cannot atomically fence PID reuse. Captured tree termination does not guarantee concurrent descendant coverage.</p></div>':'')+
 (nativeMode()&&r?.nativeTarget&&r.resourceChoices?.length?'<div class="deep-list"><h3>Runtime resource controls</h3><label for="resource-property">Property</label><select id="resource-property">'+r.resourceChoices.map(x=>'<option value="'+esc(x.property)+'">'+esc(x.label)+'</option>').join('')+'</select><label for="resource-value">New value</label><input id="resource-value" maxlength="256" placeholder="Enter requested value"><button data-native="set-resource" '+(paused||pending||nativePending?'disabled':'')+'>Apply runtime limit</button><p class="notice">Cgroup limits apply to the selected service, not an individual process. Runtime duration edits its temporary definition without restarting. Local constraints may be weaker than ancestor limits.</p></div>':'')+
 (r||tombstone?'<button id="copy-detail">Copy details</button><button id="copy-report">Copy report (JSON)</button><span id="copy-status" class="muted" role="status"></span>':'')+
 (deep.length?'<div class="deep-list"><h3>Deep inspection &amp; control</h3>'+deep.map((x,i)=>'<details><summary>'+esc(x.title)+' — '+esc(x.state)+'</summary><span>'+esc(x.reason)+'</span>'+
 (x.facts?'<dl class="properties">'+Object.entries(x.facts).map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(show(v))+'</dd>').join('')+'</dl>':'')+
 (x.rows?deepTable(x,i):'')+'</details>').join('')+'</div>':'');
 for(const button of $('#inspect').querySelectorAll('[data-native]'))button.onclick=()=>{
  if(!r?.nativeTarget||paused||pending||nativePending)return;
  const operation=button.dataset.native;
  const packet={target:r.nativeTarget,revision:r.nativeRevision??null,mode:operation==='detail'?'detail':'action',operation};
  if(operation==='set-priority'||operation==='set-affinity'){
   packet.property=operation==='set-priority'?'Nice':'CPU affinity';packet.value=$(operation==='set-priority'?'#process-nice':'#process-cpus').value.trim();if(!packet.value)return;
  }
  if(operation==='set-resource'){
   packet.property=$('#resource-property').value;packet.value=$('#resource-value').value.trim();
   if(!packet.value)return;
  }
  nativePending=true;nativeReply=null;
  try{window.webkit.messageHandlers.manager.postMessage('native:'+JSON.stringify(packet));}
  catch{nativePending=false;nativeReply={target:r.nativeTarget,result:'UNAVAILABLE',reason:'Native runtime unavailable'};}
  inspector(d);
 };
 if($('#copy-detail'))$('#copy-detail').onclick=()=>{
  const text=['Prime Manager '+(tombstone?'historical selection':'source-reported selection'), 'Host: '+show(view.source.host?.id),
   'Generation: '+show(view.source.host?.generation),'Transport: '+show(view.source.transport?.kind),'Display receipt: '+(tombstone?selectionSnapshot.receipt:view.receivedAt),'Observation: '+(tombstone?'HISTORICAL':paused?'PAUSED DISPLAY — NOT CURRENT':'DISPLAYED SOURCE OBSERVATION'),...props.map(([k,v])=>k+': '+show(v))].join('\n');
  try{window.webkit.messageHandlers.manager.postMessage('copy:'+text);}catch{window.managerCopyResult(false);}
 };
 if($('#copy-report'))$('#copy-report').onclick=()=>{
  const report=nativeSelectionReport(view.source,tombstone?selectionSnapshot.receipt:view.receivedAt,props,Boolean(tombstone||paused));
  try{window.webkit.messageHandlers.manager.postMessage('copy:'+report);}catch{window.managerCopyResult(false);}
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
window.managerNativeReply=function(reply){
 nativePending=false;nativeReply=reply;
 if(reply?.sections&&reply.target){
  const previous=nativeDetails.get(reply.target)?.find(x=>x.title==='Threads');
  nativeDetails.clear();
  nativeDetails.set(reply.target,reply.sections.map(x=>{
   const detail=x.title==='Threads'&&Array.isArray(x.rows)?nativeThreadRates(x,previous):x;
   return {...detail,reason:(x.reason??'Native detail')+' · Observation '+(reply.observed??'time unavailable')+
    (x.title==='Threads'?' · Refresh deep inspection for a second thread CPU sample':'')};
  }));
 }
 else if(reply?.operation){nativeDetails.delete(reply.target);operationLog.push(reply);if(operationLog.length>128)operationLog.shift();}
 if(view){render();if(reply?.operation)request();}
};
window.managerCopyResult=function(ok){if($('#copy-status'))$('#copy-status').textContent=ok?' Copied':' Copy unavailable';};

function updateNative(payload,previous){
 const sample=payload.nativeSample,prior=previous?.nativeSample;
 if(!sample){
  nativeHistory.clear();nativeLastClock=null;nativeSourceIdentity=null;
  nativeDetails.clear();operationLog=[];
  return;
 }
 const identity=sourceIdentity(payload);
 const sameSource=nativeSourceIdentity===identity;
 if(!sameSource){nativeHistory.clear();nativeDetails.clear();operationLog=[];nativeLastClock=null;}
 const transition=nativeClockTransition(sample.clock,nativeLastClock);
 if(transition==='STALE'||transition==='INVALID')return false;
 nativeSourceIdentity=identity;nativeLastClock=sample.clock;
 const compatiblePrior=sameSource&&transition==='CONTIGUOUS'&&prior?.boot===sample.boot?prior:null;
 const delta=(a,b)=>{try{if(a==null||b==null)return null;const n=BigInt(a)-BigInt(b);return n>=0n?n:null;}catch{return null;}};
 const cpu=id=>{
  const a=sample.cpu?.[id],b=compatiblePrior?.cpu?.[id];
  const total=delta(a?.[0],b?.[0]),idle=delta(a?.[1],b?.[1]);
  return total!==null&&total>0n&&idle!==null&&idle<=total?Number((total-idle)*10000n/total)/100:null;
 };
 const cpuValue=cpu('cpu'),asPercent=x=>x==null?null:x.toFixed(2)+'%';
 const cell=x=>({value:asPercent(x),state:x==null?'UNAVAILABLE':'SOURCE_REPORTED'});
 Object.assign(payload.overview[0],cell(cpuValue),{note:'Host CPU utilization; idle + I/O wait excluded'});
 const cv=payload.pages.Compute.rows;
 if(cv[0])cv[0].cells[2]=cell(cpuValue);
 const mem=sample.memory,memPct=mem?.MemTotal>0&&mem.MemAvailable!=null?Math.max(0,Math.min(100,(mem.MemTotal-mem.MemAvailable)*100/mem.MemTotal)):null;
 if(cv[1])cv[1].cells[2]=cell(memPct);
 for(const id of Object.keys(sample.cpu??{}).filter(x=>/^cpu[0-9]+$/.test(x))){
  cv.push({id,detail:{Denominator:'One logical CPU'},cells:[{value:id,state:'SOURCE_REPORTED'},{value:'1 logical CPU',state:'SOURCE_REPORTED'},cell(cpu(id))]});
 }
 for(const r of payload.pages.Overview.rows){
  const elapsed=compatiblePrior?delta(sample.processClocks?.[r.nativeTarget],compatiblePrior.processClocks?.[r.nativeTarget]):null;
  const ticks=delta(sample.processes?.[r.nativeTarget],compatiblePrior?.processes?.[r.nativeTarget]);
  if(ticks!==null&&elapsed!==null&&elapsed>0n&&Number.isSafeInteger(sample.clockTicks)&&sample.clockTicks>0){
   const n=Number(ticks*10000000000000n/(elapsed*BigInt(sample.clockTicks)))/100;
   r.cells[3]=cell(n);r.detail['CPU denominator']='One logical CPU';
  }
 }
 for(const r of payload.pages.Network.rows){
  const rate=nativeRatePair(sample.network?.[r.id],compatiblePrior?.network?.[r.id]);
  const c=x=>({value:x==null?null:x+' B/s',state:x==null?'UNAVAILABLE':'SOURCE_REPORTED'});
  r.cells[4]=c(rate?.[0]);r.cells[5]=c(rate?.[1]);
  r.detail['Receive rate']=r.cells[4].value;r.detail['Transmit rate']=r.cells[5].value;
 }
 for(const r of payload.pages.Hardware.rows){
  if(!r.id.startsWith('Block:'))continue;
  const name=r.id.slice(6),rate=nativeRatePair(sample.disk?.[name],compatiblePrior?.disk?.[name],512n);
  r.detail['Read rate']=rate?rate[0]+' B/s':null;
  r.detail['Write rate']=rate?rate[1]+' B/s':null;
 }
 for(const [label,value] of [['CPU usage',cpuValue],['Memory usage',memPct]]){
  nativeHistory.set(label,nativeHistoryAppend(nativeHistory.get(label)??[],value,transition==='GAP'));
 }
 payload.history=payload.history.map(g=>({...g,values:nativeHistory.get(g.label)??[],state:nativeHistory.has(g.label)?'PARTIAL':'UNAVAILABLE'}));
 payload.pages['Logs & Audit'].columns=['Source','Event','Result'];
 const receipts=new Map((payload.nativeReceipts??[]).map(x=>[x.id,x]));
 for(const x of operationLog)receipts.set(x.id,x);
 payload.pages['Logs & Audit'].rows=[...receipts.values()].map(x=>({id:x.id,cells:[{value:x.historical?'Local historical receipt':'Native Linux backend'},{value:x.operation},{value:x.result}],detail:x}));
 payload.pages['Logs & Audit'].state='PARTIAL';payload.pages['Logs & Audit'].note='Local operation receipts; historical outcomes are not current machine state. '+(payload.nativeReceiptError??'Unresolved outcomes are not automatically replayed.');
 return true;
}
function historyGraph(g){
 const values=g.values??[];
 if(!values.some(x=>Number.isFinite(x)))return '<div class="unavailable">No history supplied</div>';
 const paths=[];let path='';
 for(let i=0;i<values.length;i++){
  if(!Number.isFinite(values[i])){if(path)paths.push(path);path='';continue;}
  const x=10+i*280/Math.max(1,values.length-1),y=65-60*Math.max(0,Math.min(100,values[i]))/100;
  path+=(path?' L':'M')+x.toFixed(2)+' '+y.toFixed(2);
 }
 if(path)paths.push(path);
 return '<svg viewBox="0 0 300 70" width="100%" height="66" role="img" aria-label="'+esc(g.label)+'">'+paths.map(d=>'<path d="'+d+'" fill="none" stroke="currentColor" stroke-width="2"/>').join('')+'</svg>';
}
function render(){
 nav();
 if(!view)return;
 const d=view.pages[page];
 if(!d)return;
 const s=view.source;
 $('#online').textContent=paused?'PAUSED':nativeMode()?'NATIVE LINUX':s.state==='CONNECTED'?'CORE CONNECTED':'CORE UNAVAILABLE';$('#online').classList.toggle('off',paused||s.state!=='CONNECTED');
 const all=page==='Overview'?view.overview:d.metrics;
 $('#main').innerHTML=(page==='Overview'?'':'<div class="page-title"><h1>'+esc(page)+'</h1><span class="muted">'+esc(d.state)+'</span></div>')+
 '<div class="'+(page==='Overview'?'metrics':'subgrid')+'">'+all.map(metric).join('')+'</div>'+
 (page==='Overview'?'<div class="graphs">'+view.history.map(g=>'<div class="glass graph"><div class="panel-title">'+esc(g.label)+'</div>'+historyGraph(g)+'</div>').join('')+'</div>':'')+
 '<div class="glass" id="notice" role="status">'+esc(paused?'Display paused · ': '')+esc(d.note)+(nativeMode()&&nativeReply?.operation?'<p>Last operation: '+esc(nativeReply.operation)+' · '+esc(nativeReply.result)+' · '+esc(nativeReply.reason)+(nativeReply.readback!=null?' · '+esc(nativeReply.readback):'')+'</p>':'')+'</div>'+
 '<div class="split"><section class="glass panel"><div class="toolbar"><span class="panel-title">'+esc(page==='Overview'?'Workload inventory':page+' inventory')+'</span><span class="spacer"></span><input id="search" type="search" placeholder="Search inventory…" aria-label="Search inventory"><details class="column-picker"><summary>Columns</summary>'+d.columns.map((n,i)=>'<label><input type="checkbox" data-column="'+i+'" '+(hidden().has(i)?'':'checked')+'>'+esc(n)+'</label>').join('')+'</details></div><div id="inventory" class="table-scroll"></div><div class="pagination"><button id="prev" aria-label="Previous rows">Previous</button><span id="count" class="muted" aria-live="polite"></span><button id="next" aria-label="Next rows">Next</button></div></section><section id="inspect" class="glass panel inspector"></section></div>'+
 (page==='Overview'?'<div class="bottom">'+sourcePanel()+'<div class="glass panel"><div class="panel-title">Services &amp; automation</div><p class="muted">'+esc(nativeMode()?view.pages.Services.rows.length+' reported services':'Live supervision unavailable')+'</p></div><div class="glass panel"><div class="panel-title">Resource consumers</div><p class="muted">'+esc(nativeMode()?view.pages.Processes.rows.length+' reported process instances':'No workload accounting source')+'</p></div></div>':'')+
 '<footer class="glass footer"><span>'+esc(s.host?.architecture)+'</span><span>'+esc(nativeMode()?'Native Linux '+s.version:'Prime Core '+s.version)+'</span><span class="spacer"></span><span>'+esc(paused?'Paused · '+view.receivedAt:'Receipt '+view.receivedAt)+'</span></footer>';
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
 if(!payload||payload.schema!=='manager.desktop.view.v1'){nativeDetails.clear();nativeHistory.clear();selected=null;selectionSnapshot=null;deepOffsets.clear();$('#online').textContent='READER ERROR';$('#online').classList.add('off');view=null;$('#main').innerHTML='<div class="glass panel" role="status">Platform reader unavailable. Refresh to retry. Recorded operation receipts are retained.</div>';return;}
 if(updateNative(payload,view)===false)return;
 if(view)for(const n of pages){
  if(JSON.stringify(view.pages[n]?.columns)!==JSON.stringify(payload.pages[n]?.columns)){
   columnsByPage.delete(n);if(page===n){sort=null;offset=0;selected=null;selectionSnapshot=null;deepOffsets.clear();}
  }
 }
 if(sourceIdentity(view)!==sourceIdentity(payload)){
  selected=null;selectionSnapshot=null;deepOffsets.clear();nativeDetails.clear();nativeReply=null;
 }
 if(selected){
  const current=payload.pages[page]?.rows.find(r=>r.id===selected);
  const old=selectionSnapshot;
  const replaced=current&&old&&((old.deviceObservation&&(!current.sourceInstance||current.sourceInstance!==old.sourceInstance))||
   old.nativeTarget!==current.nativeTarget||old.nativeRevision!==current.nativeRevision);
  if(replaced){
   nativeDetails.delete(old.nativeTarget);nativeDetails.delete(current.nativeTarget);
   nativeReply=null;selected=null;selectionSnapshot=null;deepOffsets.clear();
  }else if(current)selectionSnapshot={...current,receipt:payload.receivedAt};
  else if(old?.nativeTarget){nativeDetails.delete(old.nativeTarget);nativeReply=null;deepOffsets.clear();}
 }
 // Preserve keyboard focus and ongoing search while refreshing.
 const active=document.activeElement;
 const oldTarget=view?.pages[page]?.rows.find(r=>r.id===selected)?.nativeTarget;
 const nextTarget=payload.pages[page]?.rows.find(r=>r.id===selected)?.nativeTarget;
 const resourceDraft=oldTarget&&oldTarget===nextTarget&&$('#resource-property')?{
  property:$('#resource-property').value,value:$('#resource-value').value}:null;
 const schedulingDraft=oldTarget&&oldTarget===nextTarget&&$('#process-nice')?{nice:$('#process-nice').value,cpus:$('#process-cpus').value}:null;
 const id=active?.id,navPage=active?.dataset?.page,sortKey=active?.dataset?.sort,column=active?.dataset?.column;
 const inspectorFocus=active?.closest('#inspect')?{
  operation:active.dataset.native,
  summary:active.tagName==='SUMMARY'?active.textContent:null,
  deepPrev:active.dataset.deepPrev,deepNext:active.dataset.deepNext
 }:null;
 const groupFocus=active?.classList.contains('tree-toggle')?active.textContent:null;
 const rowFocused=active?.classList.contains('row-select');
 const focusId=rowFocused?active.closest('tr')?.dataset?.identity:null;
 const openDeep=[...document.querySelectorAll('.deep-list details[open] summary')].map(x=>x.textContent);
 const columnsOpen=$('.column-picker')?.open??false;
 const scroll=$('#inventory')?.scrollTop??0;
 const start=id==='search'?active.selectionStart:null;
 view=payload;render();
 if(resourceDraft&&$('#resource-property')&&[...$('#resource-property').options].some(x=>x.value===resourceDraft.property)){
  $('#resource-property').value=resourceDraft.property;$('#resource-value').value=resourceDraft.value;
  if(id==='resource-value'||id==='resource-property')$('#'+id).focus();
 }
 if(schedulingDraft&&$('#process-nice')){$('#process-nice').value=schedulingDraft.nice;$('#process-cpus').value=schedulingDraft.cpus;if(id==='process-nice'||id==='process-cpus')$('#'+id).focus();}
 if(id==='search'){$('#search')?.focus();if(start!==null)try{$('#search').setSelectionRange(start,start);}catch{}}
 else if(navPage)$('#nav button.active')?.focus();
 else if(id&&['prev','next','refresh','pause','theme','copy-detail','copy-report'].includes(id))$('#'+id)?.focus();
 else if(sortKey!==undefined)$('#inventory [data-sort="'+sortKey+'"]')?.focus();
 else if(column!==undefined){$('.column-picker').open=true;$('.column-picker [data-column="'+column+'"]')?.focus();}
 else if(rowFocused){const target=[...document.querySelectorAll('#inventory tr[data-identity]')].find(x=>x.dataset.identity===focusId);(target?.querySelector('.row-select')??$('#inventory tr.selected .row-select')??$('#search'))?.focus();}
 if(columnsOpen&&$('.column-picker'))$('.column-picker').open=true;
 if(groupFocus){const el=[...document.querySelectorAll('#inventory .tree-toggle')].find(x=>x.textContent===groupFocus);(el??$('#search'))?.focus();}
 if(inspectorFocus&&oldTarget===nextTarget){
  const buttons=[...document.querySelectorAll('#inspect button')];
  const el=inspectorFocus.operation?buttons.find(x=>x.dataset.native===inspectorFocus.operation):
   inspectorFocus.deepPrev!==undefined?buttons.find(x=>x.dataset.deepPrev===inspectorFocus.deepPrev):
   inspectorFocus.deepNext!==undefined?buttons.find(x=>x.dataset.deepNext===inspectorFocus.deepNext):null;
  if(el&&!el.disabled)el.focus();
 }
 for(const el of document.querySelectorAll('.deep-list details'))if(openDeep.includes(el.querySelector('summary').textContent))el.open=true;
 if(inspectorFocus?.summary&&oldTarget===nextTarget)[...document.querySelectorAll('#inspect summary')].find(x=>x.textContent===inspectorFocus.summary)?.focus();
 if($('#inventory'))$('#inventory').scrollTop=scroll;
};
$('#theme').onclick=()=>{theme=theme==='dark'?'light':'dark';document.documentElement.dataset.theme=theme;$('#theme').textContent=theme==='dark'?'Light':'Dark';};
$('#pause').onclick=()=>{paused=!paused;$('#pause').setAttribute('aria-pressed',String(paused));$('#pause').textContent=paused?'Resume display':'Pause display';$('#refresh').disabled=paused||pending;render();if(!paused)request();};
$('#refresh').onclick=request;
nav();request();
setInterval(()=>{if(!view||view.source.state==='CONNECTED'||Date.now()-Date.parse(view.receivedAt)>=30000)request();},5000);
