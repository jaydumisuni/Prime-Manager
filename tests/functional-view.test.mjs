import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {InventoryModel} from '../app/model/inventory.mjs';
import {presentPage} from '../app/renderer/functional-view.mjs';
const matrix=JSON.parse(readFileSync(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url)));
const source={host:'h',lineage:'l',generation:'g',boot:'b',core:'c',provider:'native',incarnation:'i',domain:'host'};
const row=(kind,id,more={})=>({kind,id,domain:'host',revision:'r',label:id,state:'RUNNING',path:[{kind:'HOST',id:'h'}],relationships:[],...more});
test('functional matrix drives all 13 pages without historical demo rows or live actions',()=>{
 const pages=[...new Set(matrix.features.map(f=>f.surface))];
 assert.equal(pages.length,13);
 for(const page of pages){
  const v=presentPage(matrix,page);
  assert.equal(v.live,false);assert.equal(v.rows.length,0);
  assert.ok(v.metrics.every(m=>m.state==='UNAVAILABLE'));
  assert.ok(v.actions.every(a=>!a.enabled));
 }
 assert.throws(()=>presentPage(matrix,'Security'));
});
test('inventory replay supplies actual fixture labels, scoped selection, stale state and unknown telemetry',()=>{
 const m=new InventoryModel(source);
 m.begin({source,snapshot:'s',revision:'v',sequence:'1',coverage:'COMPLETE',cursor:null,nextCursor:null,
 rows:[row('workload','worker',{owner:'operator'}),row('process','process-a',{pid:'42'}),row('service','timer')]});
 const v=presentPage(matrix,'Overview',{inventory:m,selected:{kind:'workload',id:'worker',domain:'host'}});
 assert.equal(v.rows.length,1);assert.equal(v.rows[0].cells[v.columns.indexOf('Workload / process')].value,'worker');
 assert.equal(v.rows[0].cells[v.columns.indexOf('CPU')].state,'UNAVAILABLE');
 const p=presentPage(matrix,'Processes',{inventory:m,query:'process'});
 assert.equal(p.rows[0].cells[p.columns.indexOf('PID')].value,'42');
 m.disconnect();
 assert.equal(presentPage(matrix,'Processes',{inventory:m}).rows[0].cells[0].state,'STALE');
 m.rebind({...source,core:'next'});
 assert.equal(presentPage(matrix,'Processes',{inventory:m}).rows.length,0);
});
test('P1 projection-only fields map exact values without inventing unsupported readings',()=>{
 const p1={state:'PROJECTED',hardware:{state:'OBSERVED',data:{logicalCpus:'16',processor:'fixture CPU'}}};
 const v=presentPage(matrix,'Compute',{p1});
 assert.equal(v.metrics.find(m=>m.label==='Logical CPUs').value,'16');
 assert.equal(v.metrics.find(m=>m.label==='RAM available').state,'UNAVAILABLE');
});
test('independent Host data are not combined with another Host inventory',()=>{
 const m=new InventoryModel(source);
 m.begin({source,snapshot:'s',revision:'v',sequence:'1',coverage:'COMPLETE',cursor:null,nextCursor:null,rows:[row('process','a',{pid:'5'})]});
 const p1={state:'PROJECTED',host:{id:'other',generation:'g'},hardware:{state:'OBSERVED',data:{logicalCpus:'16'}}};
 const v=presentPage(matrix,'Processes',{inventory:m,p1});
 assert.equal(v.metrics.find(m=>m.label==='Logical CPUs').state,'UNAVAILABLE');
 assert.equal(v.rows[0].cells[v.columns.indexOf('PID')].value,'5');
});
