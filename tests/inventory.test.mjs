import test from 'node:test';
import assert from 'node:assert/strict';
import {InventoryModel} from '../app/model/inventory.mjs';
const source={host:'kratos-fixture',lineage:'l',generation:'g',boot:'b',core:'c',provider:'native',incarnation:'p',domain:'host'};
const row=(id,kind='process',more={})=>({kind,id,revision:'r1',domain:'host',label:id,state:'RUNNING',path:[{kind:'HOST',id:'host'}],relationships:[],...more});
const page=(rows,more={})=>({source,snapshot:'s',revision:'v1',sequence:'9007199254740993',coverage:'COMPLETE',cursor:null,nextCursor:null,rows,...more});
const event=(type,more={})=>({source,eventId:'e',sequence:'9007199254740994',baseRevision:'v1',revision:'v2',type,...more});
test('pages are atomic, source-bound, preserve large sequences',()=>{
 const m=new InventoryModel(source);assert.ok(m.begin(page([row('a')],{nextCursor:'2'})));
 assert.equal(m.view().state,'LOADING');assert.equal(m.view().rows.length,0);
 assert.ok(m.append(page([row('b')],{cursor:'2'})));
 assert.equal(m.view().sequence,'9007199254740993');assert.equal(m.view().rows.length,2);
 assert.ok(m.begin(page([row('a')],{nextCursor:'2'})));
 assert.equal(m.append(page([row('c')],{cursor:'2',revision:'wrong'})),false);
 assert.equal(m.view().state,'RESYNC_REQUIRED');assert.equal(m.view().rows.length,2);
});
test('stable instances, same PID across domains, missing relationships',()=>{
 const m=new InventoryModel(source);
 assert.ok(m.begin(page([row('native','process',{pid:'7'}),row('guest','process',{pid:'7',domain:'guest'}),
  row('work','workload',{relationships:[{role:'PRIMARY',target:{kind:'process',id:'missing',domain:'guest'}}]})])));
 assert.equal(m.resolve({kind:'process',id:'missing',domain:'guest'}).state,'UNRESOLVED');
 assert.equal(m.resolve({kind:'process',id:'native',domain:'guest'}).state,'UNRESOLVED');
 const v=m.view();v.rows[0].label='changed';assert.equal(m.view().rows[0].label,'native');
});
test('sequenced lifecycle and exact replay, tombstones, reuse rejected',()=>{
 const m=new InventoryModel(source);assert.ok(m.begin(page([row('a')])));
 const e=event('REMOVE',{target:{kind:'process',id:'a',domain:'host'}});
 assert.ok(m.event(e));assert.ok(m.event(e));
 assert.equal(m.resolve(e.target).state,'TOMBSTONE');
 assert.equal(m.event(event('ADD',{sequence:'9007199254740995',baseRevision:'v2',revision:'v3',row:row('a')})),false);
 assert.equal(m.view().state,'RESYNC_REQUIRED');
});
test('gap, conflicting replay, stale data and restart',()=>{
 const m=new InventoryModel(source);assert.ok(m.begin(page([row('a')])));
 const e=event('CHANGE',{row:row('a','process',{revision:'r2',state:'SUSPENDED'})});
 assert.ok(m.event(e));assert.equal(m.event({...e,row:row('a','process',{revision:'r3'})}),false);
 assert.equal(m.view().state,'RESYNC_REQUIRED');
 m.disconnect();assert.equal(m.resolve({kind:'process',id:'a',domain:'host'}).state,'STALE');
 m.rebind({...source,core:'next'});assert.equal(m.view().rows.length,0);
 assert.equal(m.begin(page([row('old')])),false);
});
test('invalid input never establishes current state',()=>{
 for(const rows of [[row('a'),row('a')],[row('a','process',{pid:7})],[row('a','process',{state:'FAKE'})],
  [row('a','process',{relationships:[{role:'PARENT',target:{kind:'process',id:'b',domain:'guest'}}]})]]){
  const m=new InventoryModel(source);assert.equal(m.begin(page(rows)),false);assert.equal(m.view().state,'RESYNC_REQUIRED');
 }
 const m=new InventoryModel(source);assert.ok(m.begin(page([],{nextCursor:'2'})));
 assert.equal(m.append(page([],{cursor:'2',nextCursor:'2'})),false);
});

test('same source-local instance alias can exist in distinct execution domains',()=>{
 const m=new InventoryModel(source);
 assert.ok(m.begin(page([row('same'),row('same','process',{domain:'guest'})])));
 assert.equal(m.view().rows.length,2);
 assert.equal(m.resolve({kind:'process',id:'same',domain:'guest'}).row.domain,'guest');
});
test('an event during paging requires resync instead of silently dropping a change',()=>{
 const m=new InventoryModel(source);
 assert.ok(m.begin(page([row('a')],{nextCursor:'2'})));
 assert.equal(m.event(event('ADD',{row:row('b')})),false);
 assert.equal(m.view().reason,'EVENT_DURING_SNAPSHOT');
 assert.equal(m.append(page([row('b')],{cursor:'2'})),false);
});

test('distinct updates cannot reuse an event identity inside the replay window',()=>{
 const m=new InventoryModel(source);assert.ok(m.begin(page([row('a')])));
 assert.ok(m.event(event('CHANGE',{row:row('a','process',{revision:'r2'})})));
 assert.equal(m.event(event('CHANGE',{sequence:'9007199254740995',baseRevision:'v2',revision:'v3',row:row('a','process',{revision:'r3'})})),false);
 assert.equal(m.view().reason,'REUSED_EVENT_ID');
});

test('same sequence cannot describe conflicting snapshot revision',()=>{
 const m=new InventoryModel(source);assert.ok(m.begin(page([row('a')])));
 assert.equal(m.begin(page([row('a')],{revision:'other'})),false);
 assert.equal(m.view().reason,'INCONSISTENT_SNAPSHOT_REVISION');
});
test('service definition, activation, source timestamp and missing fields remain distinct',()=>{
 const m=new InventoryModel(source);
 const observation={observedAt:'2026-11-30T00:00:00Z',receivedAt:'2026-11-30T00:00:01Z',clock:'source-us',tick:'100',limitations:[]};
 assert.ok(m.begin(page([row('def','service',{definitionRevision:'d1',serviceScope:'user',activationPolicy:'SCHEDULED',persistence:'PERSISTENT',restartCount:'9007199254740993',restartEpoch:'boot'}),
 row('run','activation',{relationships:[{role:'SERVICE',target:{kind:'service',id:'def',domain:'host'}}]})],{observation})));
 assert.deepEqual(m.metadata().observation,observation);
 assert.equal(m.resolve({kind:'service',id:'def',domain:'host'}).row.restartCount,'9007199254740993');
 assert.equal(m.resolve({kind:'activation',id:'run',domain:'host'}).row.activationPolicy,null);
});

test('same source observation can arrive at different local receipt times',()=>{
 const m=new InventoryModel(source);
 const observation={observedAt:'2026-11-30T00:00:00Z',receivedAt:'2026-11-30T00:00:01Z',clock:'source-us',tick:'100',limitations:[]};
 assert.ok(m.begin(page([row('a')],{observation,nextCursor:'2'})));
 assert.ok(m.append(page([row('b')],{observation:{...observation,receivedAt:'2026-11-30T00:00:02Z'},cursor:'2'})));
 const e=event('CHANGE',{row:row('a','process',{revision:'r2'}),observation:{...observation,tick:'101'}});
 assert.ok(m.event(e));assert.ok(m.event({...e,observation:{...e.observation,receivedAt:'2026-11-30T00:00:03Z'}}));
 assert.equal(m.metadata().state,'CURRENT');
});
test('service restart count without reset epoch is not a complete counter',()=>{
 const m=new InventoryModel(source);
 assert.equal(m.begin(page([row('def','service',{restartCount:'1'})])),false);
 assert.equal(m.view().reason,'INVALID_RESTART_COUNT');
});
