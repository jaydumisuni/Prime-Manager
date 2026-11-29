import {namedMetric,percent} from '../model/telemetry.mjs';
import {projectConstraint,projectSuspension} from '../model/resources.mjs';
import {deepInspection,serviceDependencies} from '../model/deep-inspection.mjs';
const cell=value=>({value:value??null,state:value===null||value===undefined?'UNAVAILABLE':'SOURCE_REPORTED'});
const key=r=>JSON.stringify([r.kind,r.id,r.domain]);
const sameSource=(a,b)=>['host','lineage','generation','boot','core','provider','incarnation','domain'].every(k=>a?.[k]===b?.[k]);
const displayMetric=m=>{
 if(m.unit==='RATIO'){const v=percent(m);return v===null?null:v+'%';}
 return m.value+' '+({BYTES:'B',BYTES_PER_SECOND:'B/s',MICROSECONDS:'µs',COUNT:''}[m.unit]??m.unit);
};
const fields=(r)=>({Identity:r.id,Domain:r.domain,Revision:r.revision,'Native state':r.nativeState,Owner:r.owner,Initiator:r.initiator,
 Account:r.account,'Execution path':r.path.map(x=>x.kind+': '+x.id).join(' › '),Application:r.applicationId,Runtime:r.runtime,
 'Launch identity':r.launchId,'Profile revision':r.profileRevision,'Policy revision':r.policyRevision,Architecture:r.architecture,
 Completion:r.completion,'Definition revision':r.definitionRevision,'Activation policy':r.activationPolicy,Persistence:r.persistence,
 'Restart count':r.restartCount,'Restart count epoch':r.restartEpoch,'Restart policy':r.restartPolicy,'Last exit':r.lastExit});
const cleanup=o=>Object.fromEntries(Object.entries(o).filter(([,v])=>v!==null&&v!==undefined));
// The caller must provide a source adapter that already normalized existing
// capabilities. No discovery, machine queries or fabricated source protocol.
export function applyManagedInventory(pages,managed,host){
 if(!managed?.inventory||!host)return false;
 const model=managed.inventory,meta=model.metadata();
 if(meta.source.host!==host.id||meta.source.generation!==host.generation||meta.state!=='CURRENT')return false;
 const snapshot=model.view();
 // The original metric/constraint subjects are source-scoped strings, not
 // kind-qualified IDs. Do not attribute an ambiguous subject to two rows.
 const subjectCounts=new Map();
 for(const r of snapshot.rows){
  const k=JSON.stringify([r.domain,r.id]);subjectCounts.set(k,(subjectCounts.get(k)??0)+1);
 }
 const unambiguous=r=>subjectCounts.get(JSON.stringify([r.domain,r.id]))===1;
 const metrics=new Map();
 for(const input of (managed.metrics??[]).slice(0,8192)){
  try{
   const m=namedMetric(input);
   if(m.host!==meta.source.host||m.boot!==meta.source.boot||m.core!==meta.source.core||
      m.provider!==meta.source.provider||m.incarnation!==meta.source.incarnation||m.value===null)continue;
   const k=JSON.stringify([m.domain,m.subject,m.metric]);
   if(metrics.has(k))metrics.set(k,null);else metrics.set(k,m);
  }catch{}
 }
 const metric=(r,name)=>{if(!unambiguous(r))return null;const m=metrics.get(JSON.stringify([r.domain,r.id,name]));return m?displayMetric(m):null;};
 const inspect=new Map();
 for(const p of (managed.deep??[]).slice(0,256)){
  const d=deepInspection(model,p);
  if(d.state==='UNAVAILABLE')continue;
  const k=key(d.target),prev=inspect.get(k)??[];
  if(!prev.some(x=>x.title===d.title)){prev.push(d);inspect.set(k,prev);}
 }
 const constraints=new Map();
 for(const x of (managed.constraints??[]).slice(0,1024)){
  if(!sameSource(x?.source,meta.source))continue;
  try{
   const c=projectConstraint(x.value);
   if(c.host!==meta.source.host)continue;
   const k=JSON.stringify([c.domain,c.subject]),list=constraints.get(k)??[];
   list.push(c);constraints.set(k,list);
  }catch{}
 }
 const suspended=new Map();
 for(const x of (managed.suspension??[]).slice(0,1024)){
  if(!sameSource(x?.source,meta.source))continue;
  try{const s=projectSuspension(x.value);if(s.host===meta.source.host)suspended.set(JSON.stringify([s.domain,s.subject]),s);}catch{}
 }
 const make=(r,cells)=>{
  const props=cleanup(fields(r)),deep=[...(inspect.get(key(r))??[])],scope=JSON.stringify([r.domain,r.id]);
  const cs=unambiguous(r)?constraints.get(scope)??[]:[];
  if(cs.length)deep.push({title:'Resource constraints',state:'PARTIAL',reason:'Declared and effective values remain distinct',columns:['family','layer','strength','declared','effective','contributors'],
   rows:cs.map((c,i)=>({id:String(i),values:{family:c.family,layer:c.layer,strength:c.strength,declared:c.declared,effective:c.effective,contributors:c.contributors}}))});
  const suspension=unambiguous(r)?suspended.get(scope):null;
  if(suspension)props['Effective suspension']=suspension.effective;
  if(r.kind==='service'){
   const d=serviceDependencies(model,r);
   deep.push({title:'Dependencies / failure graph',state:d.state,reason:'Reported edges; failure causality is not inferred',columns:['target','label','reported'],
    rows:d.edges.map((e,i)=>({id:String(i),values:{target:key(e.target),label:e.label,reported:e.observed}}))});
  }
  return {id:key(r),cells:cells.map(cell),detail:props,deep,group:null};
 };
 const work=snapshot.rows.filter(r=>r.kind==='workload'),proc=snapshot.rows.filter(r=>r.kind==='process'),svc=snapshot.rows.filter(r=>r.kind==='service');
 const fill=(name,rows)=>Object.assign(pages[name],{rows,state:meta.coverage,note:'Supplied normalized source · '+meta.coverage+' · '+(meta.observation?.observedAt??'Observation time unknown')});
 fill('Overview',work.map(r=>make(r,[r.label,null,r.owner,metric(r,'cpu.utilization'),metric(r,'memory.resident'),null,r.classification,r.state])));
 fill('Workloads',work.map(r=>make(r,[r.label,r.runtime,null,r.state])));
 fill('Processes',proc.map(r=>make(r,[r.label,r.pid,null,metric(r,'memory.resident'),r.state])));
 fill('Services',svc.map(r=>make(r,[r.label,r.serviceScope,r.activationLabel,r.state])));
 const startup=svc.filter(r=>r.activationPolicy!==null);
 fill('Automation',startup.map(r=>make(r,[r.label,r.activationPolicy,r.state])));
 return true;
}
