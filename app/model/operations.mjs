// Local operation presentation tracker. No dispatch, command execution or
// upstream protocol definition. A supplied source adapter owns submission.
const text=x=>typeof x==='string'&&x.length>0&&x.length<=512;
const RESULTS=new Set(['SUCCESS','FAILED','DENIED','ALREADY_SATISFIED','NO_CHANGE','PARTIAL','CANCELLED','COMMITTED_EXPECTED_DISCONNECT','UNKNOWN_FINAL_STATE']);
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
 request(id,binding,expectedDisconnect='NONE',conflictDomain=null,cancellationSupported=false){
  const target=normalize(binding);
  if(!text(id)||!SCOPES.has(expectedDisconnect)||(conflictDomain!==null&&!text(conflictDomain))||typeof cancellationSupported!=='boolean')throw Error('INVALID_REQUEST');
  const prior=this.#records.get(id);
  if(prior){
   if(!equal(target,prior.target)||expectedDisconnect!==prior.expectedDisconnect||conflictDomain!==prior.conflictDomain||cancellationSupported!==prior.cancellationSupported)throw Error('OPERATION_ID_CONFLICT');
   return false; // repeated local request never creates a new dispatch
  }
  if(conflictDomain!==null&&[...this.#records.values()].some(r=>r.target.host===target.host&&r.target.provider===target.provider&&r.conflictDomain===conflictDomain&&r.phase!=='COMPLETED'))
   throw Error('CONFLICTING_OPERATION_PENDING');
  if(this.#records.size>=this.#limit){
   // Display retention only: source-owned operation IDs/results remain
   // queryable outside this bounded local cache. Never evict uncertain work.
   const completed=[...this.#records.values()].find(r=>r.phase==='COMPLETED');
   if(!completed)throw Error('HISTORY_FULL');
   this.#records.delete(completed.id);
  }
  this.#records.set(id,{id,target,expectedDisconnect,conflictDomain,cancellationSupported,cancelRequested:false,phase:'REQUESTED',result:null,resultRevision:null,detail:null});
  return true;
 }
 requestPrepared(p){
  if(p?.state!=='PREPARED')return false;
  return this.request(p.id,p.binding,p.expectedDisconnect,p.conflictDomain,p.cancellationSupported);
 }
 requestCancellation(id){
  const r=this.#records.get(id);
  if(!r||!r.cancellationSupported||!['ACCEPTED','DISPATCHED'].includes(r.phase)||r.cancelRequested)return false;
  r.cancelRequested=true;return true;
 }
 observe(id,binding,phase,{result=null,resultRevision=null,detail=null,reconciled=false}={}){
  const record=this.#records.get(id);
  if(!record||!equal(record.target,normalize(binding))||!PHASES.has(phase)||phase==='REQUESTED')return false;
  if(typeof reconciled!=='boolean'||detail!==null&&!text(detail)||resultRevision!==null&&!text(resultRevision))return false;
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
  if(record.phase==='RECONCILE'&&phase==='COMPLETED'&&result!=='UNKNOWN_FINAL_STATE'&&!reconciled)return false;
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

// Prepare a *local presentation* of a source-supplied operation descriptor.
// No source call, effect, confirmation dialog or request dispatcher is here.
// The adapter must refresh target and preflight from the source before use.
export function prepareOperation(inventory,ref,descriptor,preflight,request,now){
 const unavailable=reason=>({state:'UNAVAILABLE',reason});
 const v=inventory.metadata(),target=inventory.resolve(ref);
 if(target.state!=='CURRENT')return unavailable('TARGET_NOT_CURRENT');
 const r=target.row,s=v.source;
 if(!descriptor||descriptor.availability!=='AVAILABLE'||descriptor.kind!==r.kind||
    !text(descriptor.operation)||!text(descriptor.version)||!text(descriptor.conflictDomain)||
    !SCOPES.has(descriptor.expectedDisconnect)||typeof descriptor.requiresConfirmation!=='boolean'||typeof descriptor.cancellationSupported!=='boolean')
  return unavailable('OPERATION_NOT_SUPPLIED');
 if(!request||!text(request.id)||!text(request.requestKey)||request.operation!==descriptor.operation||
    typeof request.confirmed!=='boolean'||!text(r.placementRevision))return unavailable('INVALID_REQUEST');
 const binding=normalize({host:s.host,boot:s.boot,core:s.core,provider:s.provider,incarnation:s.incarnation,
  domain:r.domain,kind:r.kind,targetId:r.id,targetRevision:r.revision,placementRevision:r.placementRevision,
  operation:request.operation,requestKey:request.requestKey});
 const tick=x=>typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=18446744073709551615n;
 if(!preflight||preflight.id!==request.id||!preflight.binding||!equal(binding,preflight.binding)||
    preflight.version!==descriptor.version||preflight.conflictDomain!==descriptor.conflictDomain||preflight.expectedDisconnect!==descriptor.expectedDisconnect||preflight.status!=='READY'||!text(preflight.clock)||
    !now||now.clock!==preflight.clock||!tick(now.tick)||!tick(preflight.expires)||BigInt(now.tick)>=BigInt(preflight.expires))
  return unavailable('PREFLIGHT_REFRESH_REQUIRED');
 if(descriptor.requiresConfirmation&&!request.confirmed)return {state:'CONFIRMATION_REQUIRED',target:binding};
 return {state:'PREPARED',id:request.id,binding,expectedDisconnect:descriptor.expectedDisconnect,
  conflictDomain:descriptor.conflictDomain,cancellationSupported:descriptor.cancellationSupported};
}
