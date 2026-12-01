import test from 'node:test';
import assert from 'node:assert/strict';
import {P1ReadClient,decodeP1Response} from '../app/adapters/p1-client.mjs';
const i='prime.capability.v1',h='00000000-0000-4000-8000-000000000001',body={interface:i,interface_version:'1.0',host_id:h,generation_id:'g'};
const json=x=>new TextEncoder().encode(JSON.stringify(x));
const source={
 '/v1/versions':{interface:i,supported_versions:['1.0']},
 '/v1/host':{...body,host:{host_id:h,generation_id:'g',host_arch:'x86_64',hardware_graph_revision:1}},
 '/v1/health':{...body,observed_at:'2026-11-30T00:00:00Z',status:'HEALTHY'}
};
test('supplied transport uses only known GET routes with exact version; partial failures preserve health',async()=>{
 const paths=[];
 const c=new P1ReadClient(async req=>{
  paths.push(req.path);assert.equal(req.method,'GET');
  if(req.path!=='/v1/versions')assert.equal(req.headers['Prime-Interface-Accept'],'1.0');
  return source[req.path]?{status:200,body:json(source[req.path])}:{status:503};
 });
 const v=await c.refresh();
 assert.equal(v.live,false);assert.equal(v.health.data.reported,'HEALTHY');assert.equal(v.capabilityState,'UNAVAILABLE');
 assert.deepEqual(paths,['/v1/versions','/v1/host','/v1/capabilities','/v1/hardware','/v1/storage','/v1/health']);
});
test('closing or superseding a pending refresh cannot publish its late response',async()=>{
 let resolve;
 const c=new P1ReadClient(()=>new Promise(r=>{resolve=r;}));
 const pending=c.refresh();c.close();resolve({status:200,body:json(source['/v1/versions'])});
 assert.equal(await pending,null);assert.equal(c.view(),null);
});
test('bounded response parsing rejects malformed UTF8, depth, bytes and strings',()=>{
 assert.throws(()=>decodeP1Response(new Uint8Array([255])));
 assert.throws(()=>decodeP1Response(new Uint8Array(4*1024*1024+1)));
 assert.throws(()=>decodeP1Response(new TextEncoder().encode('['.repeat(34)+'0'+']'.repeat(34))));
 assert.throws(()=>decodeP1Response(json('a'.repeat(65537))));
});

test('refresh coalesces concurrent calls and times out a nonresponding reader',async()=>{
 let calls=0;
 const c=new P1ReadClient(()=>{calls++;return new Promise(()=>{});},10);
 const a=c.refresh(),b=c.refresh();
 assert.equal(a,b);assert.equal((await a).state,'UNAVAILABLE');assert.equal(calls,1);
 assert.equal(c.view().reason,'INCOMPATIBLE_INTERFACE');c.close();
});

test('duplicate JSON members including escaped equivalents are not silently overwritten',()=>{
 for(const input of ['{"a":1,"a":2}','{"a":1,"\\u0061":2}','{"outer":{"x":1,"x":2}}','[1,]','{"a":1,}']){
  assert.throws(()=>decodeP1Response(new TextEncoder().encode(input)),input);
 }
 assert.deepEqual(decodeP1Response(json({a:[1,true,null,"ok"]})),{a:[1,true,null,"ok"]});
});
test('one timed-out optional read does not suppress independent health response',async()=>{
 const c=new P1ReadClient(async req=>{
  if(req.path==='/v1/capabilities')return new Promise(()=>{});
  return source[req.path]?{status:200,body:json(source[req.path])}:{status:503};
 },10);
 const v=await c.refresh();
 assert.equal(v.capabilityState,'UNAVAILABLE');assert.equal(v.health.state,'OBSERVED');
});

test('numeric boundary and deterministic malformed framing corpus',()=>{
 for(const n of ['1e999','-1e999','9007199254740993','-9007199254740993','9.007199254740993e15']){
  assert.throws(()=>decodeP1Response(new TextEncoder().encode('{"n":'+n+'}')));
 }
 assert.equal(decodeP1Response(json({n:'9007199254740993'})).n,'9007199254740993');
 // Prefix-truncation corpus: no incomplete document is accepted.
 const complete=JSON.stringify({source:'fixture',rows:[{id:'x',nested:['a',true,null,12]}]});
 for(let i=0;i<complete.length;i++)assert.throws(()=>decodeP1Response(new TextEncoder().encode(complete.slice(0,i))));
 for(const suffix of ['x','{}','0','\u0000'])assert.throws(()=>decodeP1Response(new TextEncoder().encode(complete+suffix)));
 assert.equal(decodeP1Response(new TextEncoder().encode(complete)).source,'fixture');
});
