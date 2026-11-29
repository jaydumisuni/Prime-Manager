// Local operation presentation tracker. No dispatch, command execution or
// upstream protocol definition. A supplied source adapter owns submission.
const text=x=>typeof x==='string'&&x.length>0&&x.length<=512;
const RESULTS=new Set(['SUCCESS','FAILED','DENIED','ALREADY_SATISFIED','NO_CHANGE','PARTIAL','COMMITTED_EXPECTED_DISCONNECT','UNKNOWN_FINAL_STATE']);
const SCOPES=new Set(['NONE','MANAGER_CLIENT','CORE_CONTROL_CHANNEL','GRAPHICAL_SESSION','PROVIDER_LINK','REMOTE_HOST_LINK','HOST_REBOOT','HOST_POWER']);
const PHASES=new Set(['REQUESTED','ACCEPTED','DISPATCHED','COMPLETED','RECONCILE']);
const bindingFields=['host','boot','core','provider','incarnation','domain','kind','targetId','targetRevision','placementRevision','operation','requestKey'];
function normalize(binding){
 if(!binding||!bindingFields.every(k=>text(binding[k])))throw Error('INVALID_OPERATION_TARGET');
 return Object.fromEntries(bindingFields.map(k=>[k,binding[k]]));
}
const equal=(a,b)=>bindingFields.every(k=>a[k]===b[k]);
export class OperationHistory{
 #records=new Map(); #limit;
 constructor(limit=256){if(!Number.isInteger(limit)||limit<1||limit>4096)throw Error('INVALID_LIMIT');this.#limit=limit;}
 request(id,binding,expectedDisconnect='NONE'){
  const target=normalize(binding);
  if(!text(id)||!SCOPES.has(expectedDisconnect))throw Error('INVALID_REQUEST');
  const prior=this.#records.get(id);
  if(prior){
   if(!equal(target,prior.target)||expectedDisconnect!==prior.expectedDisconnect)throw Error('OPERATION_ID_CONFLICT');
   return false; // repeated local request never creates a new dispatch
  }
  if(this.#records.size>=this.#limit){
   // Display retention only: source-owned operation IDs/results remain
   // queryable outside this bounded local cache. Never evict uncertain work.
   const completed=[...this.#records.values()].find(r=>r.phase==='COMPLETED');
   if(!completed)throw Error('HISTORY_FULL');
   this.#records.delete(completed.id);
  }
  this.#records.set(id,{id,target,expectedDisconnect,phase:'REQUESTED',result:null,resultRevision:null,detail:null});
  return true;
 }
 observe(id,binding,phase,{result=null,resultRevision=null,detail=null}={}){
  const record=this.#records.get(id);
  if(!record||!equal(record.target,normalize(binding))||!PHASES.has(phase)||phase==='REQUESTED')return false;
  if(detail!==null&&!text(detail)||resultRevision!==null&&!text(resultRevision))return false;
  if(phase==='COMPLETED'){
   if(!RESULTS.has(result))return false;
   if(result==='COMMITTED_EXPECTED_DISCONNECT'&&record.expectedDisconnect==='NONE')return false;
  }else if(result!==null||resultRevision!==null)return false;
  if(record.phase==='COMPLETED'){
   if(phase!=='COMPLETED')return false;
   if(record.result===result&&record.resultRevision===resultRevision&&record.detail===detail)return true;
   Object.assign(record,{phase:'RECONCILE',result:'UNKNOWN_FINAL_STATE',resultRevision:null,detail:'CONFLICTING_SOURCE_RESULTS'});
   return false;
  }
  // A source may report a final result directly after reconnect. Unknown
  // stays reconcilable; it is not a terminal success or a retry invitation.
  if(phase==='ACCEPTED'&&!['REQUESTED','ACCEPTED'].includes(record.phase))return false;
  if(phase==='DISPATCHED'&&!['REQUESTED','ACCEPTED','DISPATCHED'].includes(record.phase))return false;
  if(result==='UNKNOWN_FINAL_STATE')phase='RECONCILE';
  Object.assign(record,{phase,result,resultRevision,detail});return true;
 }
 disconnect(){
  for(const r of this.#records.values())if(r.phase!=='COMPLETED'){
   r.phase='RECONCILE';r.result='UNKNOWN_FINAL_STATE';r.resultRevision=null;r.detail='SOURCE_DISCONNECTED';
  }
 }
 view(id){const r=this.#records.get(id);return r?structuredClone(r):null;}
 list(){return structuredClone([...this.#records.values()]);}
}
