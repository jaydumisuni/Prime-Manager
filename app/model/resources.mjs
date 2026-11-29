// Normalize source-reported constraints and transition information.
// No machine enforcement, policy creation or transition execution.
const text=x=>typeof x==='string'&&x.length>0&&x.length<=512;
const uint=x=>typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=18446744073709551615n;
const FAMILIES=new Set(['CPU_WEIGHT','CPU_QUOTA','CPU_AFFINITY','PRIORITY','MEMORY','SWAP','TASK_COUNT','RUNTIME','IO_WEIGHT','IO_BANDWIDTH','STORAGE_QUOTA','GPU','NETWORK','DEVICE']);
const ORIGINS=new Set(['DECLARED','INHERITED','RUNTIME_OVERRIDE','EXTERNAL','PROVIDER','EMERGENCY','OUT_OF_BAND']);
const STRENGTH=new Set(['HARD','PROVIDER_ENFORCED','BEST_EFFORT','ADVISORY','UNKNOWN']);
function value(v){
 if(!v||typeof v!=='object')throw Error('INVALID_VALUE');
 if(v.kind==='UNKNOWN'||v.kind==='UNLIMITED'||v.kind==='UNSUPPORTED')return {kind:v.kind};
 if(v.kind==='DECIMAL'&&uint(v.value)&&text(v.unit))return {kind:v.kind,value:v.value,unit:v.unit};
 if(v.kind==='INTENT'&&text(v.value))return {kind:v.kind,value:v.value};
 if(v.kind==='RATIO'&&uint(v.numerator)&&uint(v.denominator)&&v.denominator!=='0')
  return {kind:v.kind,numerator:v.numerator,denominator:v.denominator};
 if(v.kind==='CPU_SET'&&text(v.topologyRevision)&&Array.isArray(v.ranges)&&v.ranges.length<=4096){
  let end=-1;
  const ranges=v.ranges.map(r=>{
   if(!Array.isArray(r)||r.length!==2||!r.every(n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295)||r[0]>r[1]||r[0]<=end)throw Error('INVALID_CPU_SET');
   end=r[1];return [...r];
  });
  return {kind:v.kind,topologyRevision:v.topologyRevision,ranges};
 }
 throw Error('INVALID_VALUE');
}
export function projectConstraint(input){
 if(!input||!['host','domain','subject','revision','layer'].every(k=>text(input[k]))||
  !FAMILIES.has(input.family)||!STRENGTH.has(input.strength)||
  !Array.isArray(input.contributors)||input.contributors.length>256)throw Error('INVALID_CONSTRAINT');
 const seen=new Set();
 const contributors=input.contributors.map(c=>{
  if(!c||!text(c.id)||seen.has(c.id)||!ORIGINS.has(c.origin)||!text(c.source)||!text(c.revision))throw Error('INVALID_CONTRIBUTOR');
  seen.add(c.id);return {id:c.id,origin:c.origin,source:c.source,revision:c.revision,value:value(c.value)};
 });
 // Never calculate a purported effective limit from declared contributors.
 return {host:input.host,domain:input.domain,subject:input.subject,revision:input.revision,layer:input.layer,
  family:input.family,strength:input.strength,declared:value(input.declared),effective:value(input.effective),contributors};
}
export function projectSuspension(input){
 if(!input||!['host','domain','subject','revision'].every(k=>text(input[k]))||
  !['SUSPENDED','RUNNING','UNKNOWN'].includes(input.effective)||!Array.isArray(input.causes)||input.causes.length>256)
  throw Error('INVALID_SUSPENSION');
 const seen=new Set();
 const causes=input.causes.map(c=>{
  if(!c||!text(c.id)||seen.has(c.id)||!text(c.source)||!text(c.revision))throw Error('INVALID_CAUSE');
  seen.add(c.id);return {id:c.id,source:c.source,revision:c.revision};
 });
 return {host:input.host,domain:input.domain,subject:input.subject,revision:input.revision,effective:input.effective,
  requested:causes.length>0,causes};
}
const CLASSES=new Set(['SAFE_TO_STOP','CHECKPOINTABLE','DURABLE_EXTERNAL_STATE','NON_RESUMABLE','CRITICAL','UNKNOWN']);
export function projectTransition(input){
 if(!input||!['host','revision','operation','source'].every(k=>text(input[k]))||
  !['COMPLETE','PARTIAL','UNKNOWN'].includes(input.coverage)||
  !['SAFE','BLOCKED','REQUIRES_CONFIRMATION','UNKNOWN'].includes(input.reported)||
  !Array.isArray(input.blockers)||input.blockers.length>4096)throw Error('INVALID_TRANSITION');
 const ids=new Set();
 const blockers=input.blockers.map(b=>{
  if(!b||!text(b.id)||ids.has(b.id)||!text(b.domain)||!text(b.label)||!CLASSES.has(b.classification)||
   !['ACTIVE','CLEARED','CARRIED','UNKNOWN'].includes(b.state))throw Error('INVALID_BLOCKER');
  ids.add(b.id);return {id:b.id,domain:b.domain,label:b.label,classification:b.classification,state:b.state};
 });
 let state=input.reported;
 if(state==='SAFE'&&(input.coverage!=='COMPLETE'||blockers.some(b=>!['CLEARED','CARRIED'].includes(b.state))))state='UNKNOWN';
 return {host:input.host,revision:input.revision,operation:input.operation,source:input.source,
  coverage:input.coverage,state,blockers};
}
