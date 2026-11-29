import test from 'node:test';
import assert from 'node:assert/strict';
import {metric,percent,counterDelta,MetricHistory,namedMetric,metricMeanings} from '../app/model/telemetry.mjs';
const base={host:'h',boot:'b',core:'c',provider:'p',incarnation:'i',domain:'host',subject:'cpu',metric:'usage',unit:'MICROSECONDS',
 denominatorId:'none',accountingRevision:'r',tick:'100',clock:'monotonic-us',kind:'COUNTER',provenance:'CORE_OBSERVED',value:'9007199254740993',denominator:null};
test('lossless counters and discontinuity',()=>{
 const next={...base,tick:'120',value:'9007199254740999'};
 assert.deepEqual(counterDelta(base,next),{delta:'6',elapsedTicks:'20'});
 for(const changed of [{core:'new'},{domain:'guest'},{accountingRevision:'next'},{tick:'99'},{value:'1'},{provenance:'ESTIMATED'}])
  assert.equal(counterDelta(base,{...next,...changed}),null);
});
test('ratio denominator is explicit and may exceed 100 percent',()=>{
 const ratio={...base,unit:'RATIO',kind:'GAUGE',denominatorId:'one-cpu',denominator:'100',value:'175'};
 assert.equal(percent(ratio),'175.00');
 assert.equal(percent({...ratio,value:'1',denominator:'3'}),'33.33');
 assert.throws(()=>percent({...ratio,denominator:'0'}));
 assert.throws(()=>metric({...base,value:9007199254740992}));
 assert.throws(()=>metric({...base,value:'18446744073709551616'}));
 assert.equal(percent({...ratio,provenance:'UNAVAILABLE',value:null}),null);
});
test('bounded graph history breaks on source replacement, gaps and resets',()=>{
 const h=new MetricHistory(3);
 h.append(base);h.append({...base,tick:'110',value:'9007199254740994'});
 assert.equal(h.view()[1].break,false);
 h.append({...base,tick:'120',value:'1'});assert.equal(h.view()[2].break,true);
 h.append({...base,tick:'130',provenance:'UNAVAILABLE',value:null});
 assert.equal(h.view().length,3);assert.equal(h.view()[0].break,true);assert.equal(h.view()[2].break,true);
});

test('signed temperatures, missing denominators and explicit stream gaps',()=>{
 assert.equal(metric({...base,unit:'MILLI_CELSIUS',kind:'GAUGE',value:'-5000'}).value,'-5000');
 assert.equal(percent({...base,unit:'RATIO',kind:'GAUGE',value:null,denominator:null,provenance:'UNAVAILABLE'}),null);
 const h=new MetricHistory();h.append(base);h.append({...base,tick:'110',value:'9007199254740994'},{gap:true});
 assert.equal(h.view()[1].break,true);
});
test('accounting partition is explicit; shared usage cannot become additive',()=>{
 assert.equal(metric(base).aggregation,'NON_SUMMABLE');
 const m={...base,aggregation:'DISJOINT_PARTITION',partitionId:'host-cpu'};
 assert.equal(metric(m).partitionId,'host-cpu');
 assert.throws(()=>metric({...m,provenance:'SHARED'}));
 assert.equal(counterDelta(m,{...m,tick:'120',value:'9007199254740999',partitionId:'guest-cpu'}),null);
});

test('known metric families require matching units and denominator meanings',()=>{
 const defs=metricMeanings();assert.equal(Object.keys(defs).length,28);
 const cpu={...base,metric:'cpu.time'};
 assert.equal(namedMetric(cpu).unit,'MICROSECONDS');
 assert.throws(()=>namedMetric({...cpu,unit:'BYTES'}));
 assert.throws(()=>namedMetric({...cpu,metric:'not-supported'}));
 const ratio={...cpu,metric:'cpu.utilization',unit:'RATIO',kind:'GAUGE',value:'1',denominator:'2'};
 assert.throws(()=>namedMetric(ratio));
 assert.equal(percent(namedMetric({...ratio,denominatorId:'host-capacity'})),'50.00');
});
