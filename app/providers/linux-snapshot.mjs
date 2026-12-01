import {decodeP1Response} from '../adapters/p1-client.mjs';
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const text=x=>typeof x==='string'&&x.length>0&&x.length<=4096;
const decimal=x=>typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=18446744073709551615n;
const positive=x=>Number.isSafeInteger(x)&&x>0;
function rows(v,limit){
 if(!Array.isArray(v)||v.length>limit)throw Error('NATIVE_CARDINALITY');
 const ids=new Set();
 for(const r of v){
  if(!object(r)||!text(r.id)||ids.has(r.id))throw Error('NATIVE_ROW_IDENTITY');
  ids.add(r.id);
 }
 return v;
}
export function decodeNativeSnapshot(bytes){
 const s=decodeP1Response(bytes,{maxBytes:12*1024*1024,maxNodes:300000});
 if(!object(s)||s.schema!=='manager.native.linux.v1'||!text(s.boot)||!text(s.hostname)||
    !decimal(s.monotonic_ns)||!positive(s.clock_ticks)||!object(s.cpu)||!object(s.memory_kib))throw Error('NATIVE_SCHEMA');
 for(const r of rows(s.processes,4096)){
  if(!positive(r.pid)||!decimal(r.start)||!decimal(r.ticks)||!decimal(r.rss)||!decimal(r.virtual)||
     !decimal(r.sampled_ns)||r.id!=='process:'+s.boot+':'+r.pid+':'+r.start||typeof r.name!=='string')
   throw Error('NATIVE_PROCESS_IDENTITY');
  if(r.action_revision!=null&&(typeof r.action_revision!=='string'||!/^([0-9a-f]{64})$/.test(r.action_revision)))throw Error('NATIVE_PROCESS_REVISION');
 }
 for(const [name,limit] of [['services',2048],['activation',2048],['hardware',3072],['accessories',2048],['network',1024],['power',2048],['mounts',1024]])
  rows(s[name],limit);
 return s;
}
