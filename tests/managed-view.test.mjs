import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {InventoryModel} from '../app/model/inventory.mjs';
import {deepInspection} from '../app/model/deep-inspection.mjs';
import {desktopProjection} from '../app/desktop/view.mjs';
const matrix=JSON.parse(await readFile(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url)));
const source={host:'h',lineage:'l',generation:'g',boot:'b',core:'c',provider:'native',incarnation:'i',domain:'host'};
const row=(kind,id,more={})=>({kind,id,domain:'host',revision:'r1',label:id,state:'RUNNING',path:[{kind:'HOST',id:'h'}],relationships:[],...more});
const ref={kind:'process',id:'p',domain:'host',revision:'r1'};
const p1={state:'PROJECTED',version:'1.0',host:{id:'h',generation:'g',architecture:'x86_64'},capabilities:[]};
function inventory(){
 const m=new InventoryModel(source);
 m.begin({source,snapshot:'s',revision:'v1',sequence:'1',coverage:'PARTIAL',cursor:null,nextCursor:null,rows:[
  row('workload','w'),row('process','p',{pid:'42'}),row('service','s',{activationPolicy:'BOOT',relationships:[{role:'DEPENDENCY',target:{kind:'service',id:'missing',domain:'host'}}]})
 ]});return m;
}
const detail={family:'threads',source,target:ref,coverage:'PARTIAL',rows:[{id:'t1',values:{tid:'43',name:'worker',state:'RUNNING',cpuTimeUs:'9007199254740993'}}]};
test('normalized source populates real operator pages and deep rows without creating action routes',()=>{
 const v=desktopProjection(matrix,p1,{kind:'CONTRACT_FIXTURE'},{},{inventory:inventory(),deep:[detail]});
 assert.equal(v.pages.Processes.rows[0].cells[1].value,'42');
 assert.equal(v.pages.Processes.rows[0].deep[0].rows[0].values.cpuTimeUs,'9007199254740993');
 assert.equal(v.pages.Automation.rows[0].cells[1].value,'BOOT');
 assert.equal(v.pages.Services.rows[0].deep[0].rows[0].values.reported,false);
 assert.ok(v.pages.Processes.actions.every(a=>!a.enabled));
});
test('source replacement and malformed detail cannot appear under a current target',()=>{
 const m=inventory();assert.equal(deepInspection(m,detail).state,'PARTIAL');
 assert.equal(deepInspection(m,{...detail,target:{...ref,revision:'old'}}).state,'UNAVAILABLE');
 assert.equal(deepInspection(m,{...detail,rows:[{id:'t1',values:{tid:43}}]}).state,'UNAVAILABLE');
 m.disconnect();
 assert.equal(deepInspection(m,detail).state,'UNAVAILABLE');
 assert.equal(desktopProjection(matrix,p1,{kind:'CONTRACT_FIXTURE'},{},{inventory:m,deep:[detail]}).pages.Processes.rows.length,0);
});
