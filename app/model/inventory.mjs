// Manager-local normalized inventory. Not a Prime wire schema.
// A source adapter must translate actual supplied observations into this form.
const MAX_ROWS = 4096, MAX_EVENTS = 512;
const MAX_RETAINED_UNITS=8*1024*1024,MAX_REPLAY_UNITS=1024*1024;
const KINDS = new Set(['workload','process','service','activation']);
const COVERAGE = new Set(['COMPLETE','PARTIAL','FILTERED','TRUNCATED','DEGRADED']);
const STATES = new Set(['ADMITTED','STARTING','RUNNING','SUSPENDED','STOPPING','COMPLETED','FAILED','INTERRUPTED','LOST_OR_UNKNOWN','UNKNOWN']);
const LAYERS = new Set(['HOST','PROVIDER','VM','CONTAINER','RUNTIME','PROCESS','OTHER']);
const text = v => typeof v === 'string' && v.length > 0 && v.length <= 512;
const obj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const counter = v => typeof v === 'string' && /^(0|[1-9][0-9]{0,19})$/.test(v) && BigInt(v) <= 18446744073709551615n;
const sourceFields = ['host','lineage','generation','boot','core','provider','incarnation','domain'];
const sameSource = (a,b) => sourceFields.every(k=>a?.[k]===b?.[k]);
const copySource = s => {
  if (!obj(s)||!sourceFields.every(k=>text(s[k]))) throw Error('INVALID_SOURCE');
  return Object.fromEntries(sourceFields.map(k=>[k,s[k]]));
};
const key = (kind,id,domain) => JSON.stringify([kind,id,domain]);
function optional(v){if(v===null||v===undefined)return null;if(!text(v))throw Error('INVALID_TEXT');return v;}
function enumOptional(v,values){if(v===undefined||v===null)return null;if(!values.includes(v))throw Error('INVALID_ENUM');return v;}
function observation(v){
 if(v===undefined||v===null)return null;
 if(!obj(v)||!text(v.observedAt)||!text(v.receivedAt)||
   !(v.clock===null&&v.tick===null||text(v.clock)&&counter(v.tick))||
   !Array.isArray(v.limitations)||v.limitations.length>64||!v.limitations.every(text))throw Error('INVALID_OBSERVATION');
 return {observedAt:v.observedAt,receivedAt:v.receivedAt,clock:v.clock,tick:v.tick,limitations:[...v.limitations]};
}
// Receipt time is client-local and can legitimately differ on replay/pages.
function observationIdentity(v){
 if(v===null)return null;
 const {receivedAt,...source}=v;return source;
}
function restartCount(r){
 if(r.restartCount===null||r.restartCount===undefined)return null;
 if(!counter(r.restartCount)||!text(r.restartEpoch))throw Error('INVALID_RESTART_COUNT');
 return r.restartCount;
}
function reference(r){
  if(!obj(r)||!KINDS.has(r.kind)||!text(r.id)||!text(r.domain))throw Error('INVALID_REFERENCE');
  return {kind:r.kind,id:r.id,domain:r.domain};
}
function row(r){
  if(!obj(r)||!KINDS.has(r.kind)||!text(r.id)||!text(r.revision)||!text(r.domain)||!text(r.label))
    throw Error('INVALID_ROW');
  if(!STATES.has(r.state))throw Error('INVALID_LIFECYCLE');
  if(!Array.isArray(r.path)||r.path.length>16||!r.path.every(x=>obj(x)&&LAYERS.has(x.kind)&&text(x.id)))
    throw Error('INVALID_PATH');
  if(!Array.isArray(r.relationships)||r.relationships.length>128)throw Error('INVALID_RELATIONSHIPS');
  const relationships=r.relationships.map(x=>{
    if(!['PRIMARY','SHARED','SERVICE','PARENT','ACTIVATION','DEPENDENCY','UNATTRIBUTED'].includes(x?.role))throw Error('INVALID_RELATIONSHIP');
    const target=reference(x.target);
    if(x.role==='PARENT'&&(r.kind!=='process'||target.kind!=='process'||target.domain!==r.domain||target.id===r.id))throw Error('INVALID_PARENT');
    return {role:x.role,target};
  });
  if(new Set(relationships.map(x=>JSON.stringify(x))).size!==relationships.length)throw Error('DUPLICATE_RELATIONSHIP');
  const pid=r.pid??null;
  if(pid!==null&&(r.kind!=='process'||!counter(pid)))throw Error('INVALID_PID');
  return {kind:r.kind,id:r.id,revision:r.revision,domain:r.domain,label:r.label,state:r.state,
    nativeState:optional(r.nativeState),owner:optional(r.owner),initiator:optional(r.initiator),
    account:optional(r.account),launchId:optional(r.launchId),placementRevision:optional(r.placementRevision),
    classification:optional(r.classification),applicationId:optional(r.applicationId),profileRevision:optional(r.profileRevision),
    policyRevision:optional(r.policyRevision),runtime:optional(r.runtime),architecture:optional(r.architecture),
    executableRevision:optional(r.executableRevision),completion:enumOptional(r.completion,['SUCCEEDED','FAILED','TERMINATED','CRASHED','INTERRUPTED','UNKNOWN']),
    definitionRevision:optional(r.definitionRevision),serviceScope:optional(r.serviceScope),
    persistence:enumOptional(r.persistence,['PERSISTENT','TRANSIENT','SESSION','PROVIDER','UNKNOWN']),
    activationPolicy:enumOptional(r.activationPolicy,['BOOT','LOGIN','ON_DEMAND','EVENT','SCHEDULED','MANUAL','DISABLED','UNKNOWN']),
    activationLabel:optional(r.activationLabel),restartPolicy:optional(r.restartPolicy),lastExit:optional(r.lastExit),
    restartCount:restartCount(r),
    restartEpoch:optional(r.restartEpoch),
    path:r.path.map(x=>({kind:x.kind,id:x.id})),relationships,pid};
}
const rowKey=r=>key(r.kind,r.id,r.domain);
// One inventory stream/consistency domain per instance. No global atomicity claim.
export class InventoryModel{
  #source; #revision; #seq; #rows=new Map(); #tombstones=new Map(); #seen=new Map(); #eventIds=new Map();
  #retainedUnits=0;#replayUnits=0;#observation=null;
  #state='EMPTY'; #coverage='PARTIAL'; #reason=null; #pending=null;
  constructor(source){this.#source=copySource(source);}
  #resync(reason){this.#state='RESYNC_REQUIRED';this.#reason=reason;this.#pending=null;return false;}
  begin(page){
    this.#pending=null;
    // Existing rows can remain on screen, explicitly stale while paging.
    this.#state='LOADING';this.#reason=null;
    try{
      if(!obj(page)||!sameSource(page.source,this.#source)||!text(page.snapshot)||!text(page.revision)
         ||!counter(page.sequence)||!COVERAGE.has(page.coverage)||page.cursor!==null)
        throw Error('INVALID_SNAPSHOT');
      if(this.#seq!==undefined&&BigInt(page.sequence)<BigInt(this.#seq))throw Error('STALE_SNAPSHOT');
      if(this.#seq===page.sequence&&this.#revision!==page.revision)throw Error('INCONSISTENT_SNAPSHOT_REVISION');
      this.#pending={snapshot:page.snapshot,revision:page.revision,sequence:page.sequence,coverage:page.coverage,
        cursor:null,cursors:new Set(),rows:new Map(),units:0,observation:observation(page.observation)};
      return this.append(page);
    }catch(e){return this.#resync(e.message);}
  }
  append(page){
    try{
      const p=this.#pending;
      if(!p||!obj(page)||!sameSource(page.source,this.#source)||page.snapshot!==p.snapshot||
        page.revision!==p.revision||page.sequence!==p.sequence||page.coverage!==p.coverage||page.cursor!==p.cursor||JSON.stringify(observationIdentity(observation(page.observation)))!==JSON.stringify(observationIdentity(p.observation)))
        throw Error('SNAPSHOT_MISMATCH');
      if(!Array.isArray(page.rows)||page.rows.length+p.rows.size>MAX_ROWS||
        !(page.nextCursor===null||text(page.nextCursor)))throw Error('INVALID_PAGE');
      for(const r of page.rows){const v=row(r);const k=rowKey(v);if(p.rows.has(k))throw Error('DUPLICATE_ROW');p.units+=JSON.stringify(v).length;if(p.units>MAX_RETAINED_UNITS)throw Error('INVENTORY_SIZE_LIMIT');p.rows.set(k,v);}
      p.observation=observation(page.observation);
      if(page.nextCursor!==null){
        if(p.cursors.has(page.nextCursor)||p.cursors.size>=128)throw Error('CURSOR_LOOP');
        p.cursors.add(page.nextCursor);p.cursor=page.nextCursor;return true;
      }
      this.#rows=p.rows;this.#retainedUnits=p.units;this.#observation=p.observation;this.#revision=p.revision;this.#seq=p.sequence;this.#coverage=p.coverage;
      this.#tombstones.clear();this.#seen.clear();this.#eventIds.clear();this.#replayUnits=0;this.#pending=null;this.#state='CURRENT';this.#reason=null;
      return true;
    }catch(e){return this.#resync(e.message);}
  }
  expire(){return this.#resync('SNAPSHOT_EXPIRED');}
  disconnect(){this.#state='STALE';this.#pending=null;this.#reason='SOURCE_DISCONNECTED';}
  rebind(source){
    const next=copySource(source);
    if(sameSource(next,this.#source))return;
    this.#source=next;this.#observation=null;this.#revision=undefined;this.#seq=undefined;
    this.#rows.clear();this.#retainedUnits=0;this.#tombstones.clear();this.#seen.clear();this.#eventIds.clear();this.#replayUnits=0;this.#pending=null;
    this.#state='EMPTY';this.#coverage='PARTIAL';this.#reason='SOURCE_CHANGED';
  }
  event(e){
    if(this.#state==='LOADING')return this.#resync('EVENT_DURING_SNAPSHOT');
    if(this.#state!=='CURRENT')return false;
    try{
      if(!obj(e)||!sameSource(e.source,this.#source)||!counter(e.sequence)||!text(e.eventId)
        ||!text(e.baseRevision)||!text(e.revision))throw Error('INVALID_EVENT');
      let normalized;
      if(e.type==='ADD'||e.type==='CHANGE')normalized=row(e.row);
      else if(e.type==='REMOVE')normalized=reference(e.target);
      else if(e.type==='HEARTBEAT')normalized=null;
      else throw Error('UNKNOWN_EVENT');
      // Exact normalized replay comparison; no unbounded event journal.
      const obs=observation(e.observation);
      const stamp=JSON.stringify([e.sequence,e.eventId,e.baseRevision,e.revision,e.type,normalized,observationIdentity(obs)]);
      if(this.#seen.has(e.sequence)){
        if(this.#seen.get(e.sequence).stamp!==stamp)throw Error('CONFLICTING_REPLAY');
        return true;
      }
      if(this.#eventIds.has(e.eventId))throw Error('REUSED_EVENT_ID');
      if(BigInt(e.sequence)!==BigInt(this.#seq)+1n||e.baseRevision!==this.#revision)
        throw Error('STREAM_GAP');
      if(e.type==='HEARTBEAT'){
        if(e.revision!==this.#revision)throw Error('HEARTBEAT_REVISION');
      }else if(e.revision===this.#revision){throw Error('UNCHANGED_REVISION');
      }else if(e.type==='REMOVE'){
        const k=key(normalized.kind,normalized.id,normalized.domain),old=this.#rows.get(k);
        if(!old||old.domain!==normalized.domain)throw Error('UNKNOWN_TARGET');
        if(this.#tombstones.size>=MAX_ROWS)throw Error('TOMBSTONE_LIMIT');
        this.#rows.delete(k);this.#tombstones.set(k,old);
      }else{
        const k=rowKey(normalized),old=this.#rows.get(k);
        if(e.type==='ADD'&&(old||this.#tombstones.has(k)||this.#rows.size>=MAX_ROWS))throw Error('INVALID_ADD');
        if(e.type==='CHANGE'&&(!old||old.domain!==normalized.domain||old.revision===normalized.revision))throw Error('INVALID_CHANGE');
        const units=this.#retainedUnits+JSON.stringify(normalized).length-(old?JSON.stringify(old).length:0);
        if(units>MAX_RETAINED_UNITS)throw Error('INVENTORY_SIZE_LIMIT');
        this.#retainedUnits=units;this.#rows.set(k,normalized);
      }
      this.#seq=e.sequence;this.#revision=e.revision;this.#observation=obs;this.#seen.set(e.sequence,{stamp,id:e.eventId});this.#eventIds.set(e.eventId,e.sequence);this.#replayUnits+=stamp.length;
      while(this.#seen.size>MAX_EVENTS||this.#replayUnits>MAX_REPLAY_UNITS){const oldest=this.#seen.keys().next().value;const saved=this.#seen.get(oldest);this.#replayUnits-=saved.stamp.length;this.#eventIds.delete(saved.id);this.#seen.delete(oldest);}
      return true;
    }catch(err){return this.#resync(err.message);}
  }
  metadata(){
    return structuredClone({source:this.#source,revision:this.#revision??null,sequence:this.#seq??null,
      observation:this.#observation,state:this.#state,coverage:this.#coverage,reason:this.#reason});
  }
  view(){
    return {...this.metadata(),rows:structuredClone([...this.#rows.values()]),tombstones:structuredClone([...this.#tombstones.values()])};
  }
  resolve(ref){
    const r=reference(ref),k=key(r.kind,r.id,r.domain);
    const v=this.#rows.get(k),t=this.#tombstones.get(k);
    if(v?.domain===r.domain)return {state:this.#state==='CURRENT'?'CURRENT':'STALE',row:structuredClone(v)};
    if(t?.domain===r.domain)return {state:'TOMBSTONE',row:structuredClone(t)};
    return {state:'UNRESOLVED',row:null};
  }
}
