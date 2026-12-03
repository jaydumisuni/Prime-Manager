import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const {nativeRatePair,nativeClockTransition,nativeHistoryAppend,nativeSelectionReport,nativeThreadRates}=createRequire(import.meta.url)('../app/desktop/native-rates.js');
const a={identity:'device:1',clock:'1000000000',counters:['9007199254740993','5']};
const b={identity:'device:1',clock:'3000000000',counters:['9007199254741003','9']};
test('exact network and disk counter deltas',()=>{
 assert.deepEqual(nativeRatePair(b,a),['5','2']);
 assert.deepEqual(nativeRatePair(b,a,512n),['2560','1024']);
});
test('no cross-source, reset, missing or malformed rate',()=>{
 for(const bad of [null,{...b,identity:'new'},{...b,clock:a.clock},{...b,counters:['1','9']},{...b,counters:['bad','9']},{...b,counters:[null,'9']}])
  assert.equal(nativeRatePair(bad,a),null);
});

test('native pull clock rejects stale observations and marks gaps',()=>{
 assert.equal(nativeClockTransition('100',null),'INITIAL');
 assert.equal(nativeClockTransition('100','100'),'STALE');
 assert.equal(nativeClockTransition('99','100'),'STALE');
 assert.equal(nativeClockTransition('bad','100'),'INVALID');
 assert.equal(nativeClockTransition('101','100'),'CONTIGUOUS');
 assert.equal(nativeClockTransition('40000000100','100'),'GAP');
});
test('bounded telemetry history survives high-rate input without joining gaps',()=>{
 let h=[];
 for(let i=0;i<10000;i++)h=nativeHistoryAppend(h,i%101);
 assert.equal(h.length,120);
 h=nativeHistoryAppend(h,42,true);
 assert.equal(h.at(-2),null);assert.equal(h.at(-1),42);
 h=nativeHistoryAppend(h,undefined);
 assert.equal(h.at(-1),null);
});
test('selection report preserves exact values, missing fields and historical provenance',()=>{
 const source={host:{id:'h',generation:'boot'},transport:{kind:'LINUX_NATIVE'}};
 const r=JSON.parse(nativeSelectionReport(source,'receipt',[['Exact','9007199254740993'],['Missing',null]],true));
 assert.equal(r.observation,'HISTORICAL');assert.equal(r.source.generation,'boot');
 assert.equal(r.facts.Exact,'9007199254740993');assert.equal(r.facts.Missing,null);
 assert.equal(JSON.parse(nativeSelectionReport(source,'receipt',[],false)).observation,'DISPLAYED_SOURCE_OBSERVATION');
});

test('thread CPU uses exact tick deltas and never crosses identity, gap or reset',()=>{
 const label='CPU (% of one logical CPU)';
 const section=(id,ticks,clock,hz='100')=>({columns:['TID','Instance','CPU_ticks'],rows:[{id:'0',values:{TID:'42',Instance:id,CPU_ticks:ticks,'Sample clock (ns)':clock,'Clock ticks/sec':hz}}]});
 const a=section('thread:b:1:1:42:10','9007199254740993','1000000000');
 const b=section('thread:b:1:1:42:10','9007199254741043','2000000000');
 const read=(x,previous)=>nativeThreadRates(x,previous).rows[0].values[label];
 assert.equal(read(a,null),null);
 assert.equal(read(b,a),'50.00%');
 assert.equal(read(section('thread:b:1:1:42:11','9007199254741043','2000000000'),a),null);
 assert.equal(read(section(a.rows[0].values.Instance,'1','2000000000'),a),null);
 assert.equal(read(section(a.rows[0].values.Instance,'9007199254741043','40000000000'),a),null);
 assert.equal(read(section(a.rows[0].values.Instance,'9007199254741043','2000000000','250'),a),null);
 assert.equal(read(a,a),null);
});
