// Adapter of the existing P1 read interface, recovered from Prime OS main.
// Pure projection of supplied responses. Does not open a socket or submit effects.
import {projectP1Fixture} from '../renderer/p1-preview.mjs';
import {projectP1Accessories} from '../renderer/p1-accessories.mjs';
export const P1_INTERFACE='prime.capability.v1';
export const P1_VERSION='1.0';
export const P1_ROUTES=Object.freeze({
 versions:'/v1/versions',host:'/v1/host',capabilities:'/v1/capabilities',
 hardware:'/v1/hardware',storage:'/v1/storage',health:'/v1/health',applications:'/v1/applications'
});
const obj=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const text=v=>typeof v==='string'&&v.length>0&&v.length<=512;
const safeText=v=>text(v)?v:null;
const exactNumber=v=>Number.isSafeInteger(v)&&v>=0?String(v):null;
const bound=(v,n)=>Array.isArray(v)&&v.length<=n;
const unavailable=reason=>({state:'UNAVAILABLE',reason,data:null});
export function selectP1Version(versions){
 if(!obj(versions)||versions.interface!==P1_INTERFACE||!bound(versions.supported_versions,64)||
    !versions.supported_versions.every(text)||new Set(versions.supported_versions).size!==versions.supported_versions.length)return null;
 return versions.supported_versions.includes(P1_VERSION)?P1_VERSION:null;
}
function scoped(r,h){
 return obj(r)&&r.interface===P1_INTERFACE&&r.interface_version===P1_VERSION&&
  r.host_id===h.host_id&&r.generation_id===h.generation_id;
}
function hardware(r,h){
 if(!scoped(r,h)||r.graph?.schema!=='prime.hardware-graph.v1'||!obj(r.graph.inventory)||
    !text(r.graph.observed_at))return unavailable('INVALID_HARDWARE');
 const g=r.graph,i=g.inventory;
 if(exactNumber(g.revision)===null||exactNumber(h.hardware_graph_revision)===null||g.revision!==h.hardware_graph_revision)
  return unavailable('HARDWARE_REVISION_MISMATCH_OR_UNREPRESENTABLE');
 return {state:'OBSERVED',data:{revision:exactNumber(g.revision),observedAt:g.observed_at,
  architecture:safeText(i.host_arch),processor:safeText(i.cpu?.model),logicalCpus:exactNumber(i.cpu?.logical_cpus),
  memoryBytes:exactNumber(i.memory?.total_bytes),system:safeText(i.system?.product_name),
  board:safeText(i.system?.board_name),firmware:safeText(i.firmware?.bios_version)}};
}
const capacityKeys=['total_bytes','free_bytes','available_bytes','used_bytes','reserved_bytes'];
function capacity(c){
 if(!obj(c))return null;
 const values=Object.fromEntries(capacityKeys.map(k=>[k,exactNumber(c[k])]));
 if(capacityKeys.some(k=>values[k]===null))return null;
 if(BigInt(values.available_bytes)>BigInt(values.free_bytes)||BigInt(values.free_bytes)>BigInt(values.total_bytes)||
    BigInt(values.used_bytes)+BigInt(values.free_bytes)!==BigInt(values.total_bytes)||
    BigInt(values.reserved_bytes)+BigInt(values.available_bytes)!==BigInt(values.free_bytes))return null;
 return values;
}
function storage(r,h){
 if(!scoped(r,h)||r.inventory?.schema!=='prime.storage-inventory.v1'||!text(r.inventory.observed_at)||
    !bound(r.inventory.mounts,4096))return unavailable('INVALID_STORAGE');
 const i=r.inventory,seen=new Set(),mounts=[];
 for(const m of i.mounts){
  if(!obj(m)||!text(m.mount_point)||!text(m.filesystem_type)||!text(m.filesystem_key)||exactNumber(m.mount_id)===null||
     !['LOCAL_PHYSICAL','REMOTE','MEMORY','OVERLAY','VIRTUAL','UNKNOWN'].includes(m.scope)||seen.has(m.mount_id))return unavailable('INVALID_MOUNT');
  seen.add(m.mount_id);
  mounts.push({id:exactNumber(m.mount_id),path:m.mount_point,filesystem:m.filesystem_type,
   filesystemKey:m.filesystem_key,scope:m.scope,capacity:capacity(m.capacity)});
 }
 return {state:'OBSERVED',data:{observedAt:i.observed_at,mounts,localPhysicalTotals:capacity(i.local_physical_totals),
  pressure:['NORMAL','LOW','CRITICAL','UNKNOWN'].includes(i.pressure?.state)?i.pressure.state:'UNKNOWN'}};
}
function health(r,h){
 if(!scoped(r,h)||!text(r.observed_at)||!['HEALTHY','DEGRADED','FAILED','UNKNOWN'].includes(r.status))return unavailable('INVALID_HEALTH');
 return {state:'OBSERVED',data:{reported:r.status,observedAt:r.observed_at}};
}
function system(caps,h){
 const c=caps.capabilities.find(v=>v.capability_id==='prime.system.status');
 if(!c||c.capability_version!=='1.0.0'||!['AVAILABLE','DEGRADED'].includes(c.availability)||
    c.placement?.host_id!==h.host_id||c.provider?.generation_id!==h.generation_id||
    c.resources?.schema!=='prime.system-status.v1'||!text(c.resources.observed_at))return unavailable('SYSTEM_STATUS_UNAVAILABLE');
 const r=c.resources;
 if(![r.network_links,r.power_supplies,r.thermal_zones].every(v=>bound(v,4096)))return unavailable('INVALID_SYSTEM_STATUS');
 const links=[],supplies=[],thermal=[];
 for(const n of r.network_links){
  if(!text(n?.interface)||typeof n.wireless!=='boolean')return unavailable('INVALID_NETWORK_LINK');
  links.push({interface:n.interface,wireless:n.wireless,state:safeText(n.oper_state),carrier:typeof n.carrier==='boolean'?n.carrier:null});
 }
 for(const p of r.power_supplies){
  if(!text(p?.kernel_name))return unavailable('INVALID_POWER_SUPPLY');
  supplies.push({name:p.kernel_name,type:safeText(p.supply_type),status:safeText(p.status),online:typeof p.online==='boolean'?p.online:null,
   percent:Number.isInteger(p.capacity_percent)&&p.capacity_percent>=0&&p.capacity_percent<=100?p.capacity_percent:null});
 }
 for(const t of r.thermal_zones){
  if(!text(t?.kernel_name))return unavailable('INVALID_THERMAL_ZONE');
  thermal.push({name:t.kernel_name,type:safeText(t.zone_type),milliCelsius:Number.isSafeInteger(t.temperature_millicelsius)?String(t.temperature_millicelsius):null});
 }
 return {state:'OBSERVED',data:{observedAt:r.observed_at,links,supplies,thermal,internetReachability:'UNKNOWN'}};
}
export function projectP1Reads(responses){
 if(!obj(responses)||!selectP1Version(responses.versions))return unavailable('INCOMPATIBLE_INTERFACE');
 const host=responses.host,h=host?.host;
 if(!obj(host)||host.interface!==P1_INTERFACE||host.interface_version!==P1_VERSION||
    !obj(h)||typeof h.host_id!=='string'||!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(h.host_id)||
    !text(h.host_arch)||!text(h.generation_id))return unavailable('INVALID_HOST');
 const summary=projectP1Fixture(host,responses.capabilities);
 const capsOk=summary.state==='PREVIEW';
 const hardwareView=hardware(responses.hardware,h);
 const accessories=hardwareView.state==='OBSERVED'?projectP1Accessories(responses.host,responses.hardware):unavailable(hardwareView.reason);
 return {state:'PROJECTED',mode:'SUPPLIED_RESPONSES',live:false,version:P1_VERSION,host:{id:h.host_id,architecture:h.host_arch,generation:h.generation_id},
  capabilityState:capsOk?'OBSERVED':'UNAVAILABLE',capabilityReason:capsOk?null:summary.reason,capabilities:capsOk?summary.capabilities:[],hardware:hardwareView,storage:storage(responses.storage,h),health:health(responses.health,h),
  accessories,system:capsOk?system(responses.capabilities,h):unavailable(summary.reason),actions:[]};
}
