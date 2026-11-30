// Manager-local structured inspection of supplied, normalized detail.
// These are presentation families, not Prime wire schemas or new collectors.
const text=v=>typeof v==='string'&&v.length>0&&v.length<=4096;
const decimal=v=>typeof v==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(v)&&BigInt(v)<=18446744073709551615n;
const sourceKeys=['host','lineage','generation','boot','core','provider','incarnation','domain'];
const same=(a,b,keys)=>keys.every(k=>a?.[k]===b?.[k]);
const families=Object.freeze({
 threads:{label:'Threads',kind:'process',fields:{tid:'decimal',name:'text',state:'text',cpuTimeUs:'decimal'}},
 files:{label:'Open files / deleted-open files',kind:'process',fields:{fd:'decimal',path:'text',deleted:'boolean',mode:'text'}},
 maps:{label:'Memory maps',kind:'process',fields:{start:'text',end:'text',sizeBytes:'decimal',backing:'text',rssBytes:'decimal'}},
 directory:{label:'Working directory',kind:'process',fields:{path:'text'}},
 sockets:{label:'Sockets / listeners',kind:'process',fields:{protocol:'text',localEndpoint:'text',remoteEndpoint:'text',state:'text',owner:'text'}},
 io:{label:'Detailed I/O',kind:'process',fields:{readBytes:'decimal',writeBytes:'decimal',readOps:'decimal',writeOps:'decimal'}},
 faults:{label:'Page faults / context switches',kind:'process',fields:{minorFaults:'decimal',majorFaults:'decimal',voluntarySwitches:'decimal',involuntarySwitches:'decimal'}},
 swap:{label:'Swap / limits',kind:'process',fields:{swapBytes:'decimal',name:'text',value:'text',unit:'text'}},
 crashes:{label:'OOM / crash history',kind:'process',fields:{observedAt:'text',outcome:'text',reason:'text'}},
 gpu:{label:'GPU engines / VRAM',kind:'process',fields:{engine:'text',vramBytes:'decimal',sharedBytes:'decimal',usage:'text'}},
 network:{label:'Network attribution',kind:'process',fields:{interface:'text',receivedBytes:'decimal',transmittedBytes:'decimal',accountingDomain:'text'}}
});
export function deepInspection(inventory,packet){
 const unavailable=reason=>({state:'UNAVAILABLE',reason,rows:[]});
 if(!packet||!Object.hasOwn(families,packet.family))return unavailable('UNKNOWN_DETAIL_FAMILY');
 const family=families[packet.family],meta=inventory.metadata();
 if(!same(packet.source,meta.source,sourceKeys)||meta.state!=='CURRENT'||!packet.target||packet.target.kind!==family.kind)
  return unavailable('SOURCE_OR_TARGET_CHANGED');
 let target;
 try{target=inventory.resolve(packet.target);}catch{return unavailable('INVALID_TARGET');}
 if(target.state!=='CURRENT'||target.row.revision!==packet.target.revision)return unavailable('TARGET_REVISION_CHANGED');
 if(!['COMPLETE','PARTIAL','TRUNCATED','UNAVAILABLE'].includes(packet.coverage)||!Array.isArray(packet.rows)||
    packet.rows.length>4096||(packet.coverage==='UNAVAILABLE'&&packet.rows.length))return unavailable('INVALID_COVERAGE');
 const seen=new Set(),rows=[];let units=0;
 for(const r of packet.rows){
  if(!r||!text(r.id)||seen.has(r.id)||!r.values||typeof r.values!=='object'||Array.isArray(r.values)||
     Object.keys(r.values).some(k=>!Object.hasOwn(family.fields,k)))return unavailable('INVALID_DETAIL_ROW');
  seen.add(r.id);
  const values={};
  for(const [k,type] of Object.entries(family.fields)){
   const v=r.values[k]??null;
   if(v!==null&&!(type==='text'?text(v):type==='decimal'?decimal(v):typeof v==='boolean'))return unavailable('INVALID_DETAIL_VALUE');
   values[k]=v;
  }
  units+=JSON.stringify([r.id,values]).length;
  if(units>2*1024*1024)return unavailable('DETAIL_SIZE_LIMIT');
  rows.push({id:r.id,values});
 }
 return {title:family.label,state:packet.coverage,reason:'Source-reported detail; no completeness beyond supplied coverage',
  source:structuredClone(meta.source),target:structuredClone(packet.target),rows,columns:Object.keys(family.fields)};
}
// Dependency edges are source observations. Unknown/out-of-scope endpoints
// stay unresolved; this does not infer startup order or failure causality.
export function serviceDependencies(inventory,ref){
 const v=inventory.resolve(ref);
 if(v.state!=='CURRENT'||v.row.kind!=='service')return {state:'UNAVAILABLE',edges:[]};
 const edges=v.row.relationships.filter(r=>r.role==='DEPENDENCY').map(r=>{
  const d=inventory.resolve(r.target);
  return {target:r.target,observed:d.state==='CURRENT',label:d.state==='CURRENT'?d.row.label:null};
 });
 return {state:'PARTIAL',edges};
}
