import test from 'node:test';
import assert from 'node:assert/strict';
import {InventoryModel} from '../app/model/inventory.mjs';
import {DetailSelection} from '../app/model/detail.mjs';
import {prepareOperation} from '../app/model/operations.mjs';
const source={host:'h',lineage:'l',generation:'g',boot:'b',core:'c',provider:'native',incarnation:'p',domain:'host'};
const row={kind:'process',id:'a',revision:'r1',domain:'host',label:'worker',state:'RUNNING',path:[{kind:'HOST',id:'h'}],relationships:[],placementRevision:'p1'};
const ref={kind:'process',id:'a',domain:'host'};
function inventory(){
 const m=new InventoryModel(source);
 m.begin({source,snapshot:'s',revision:'v1',sequence:'1',coverage:'COMPLETE',cursor:null,nextCursor:null,rows:[row]});return m;
}
const change={source,eventId:'e2',sequence:'2',baseRevision:'v1',revision:'v2',type:'CHANGE',row:{...row,revision:'r2'}};
test('late detail never attaches to a changed or replaced process',()=>{
 const m=inventory(),d=new DetailSelection();
 const {ticket}=d.select(m,ref);
 const reply={...ticket,coverage:'PARTIAL',fields:[{name:'Executable',value:'/fixture/worker'}]};
 assert.ok(d.accept(m,reply));assert.equal(d.view(m).state,'CURRENT');
 m.event(change);assert.equal(d.view(m).state,'REFRESH_REQUIRED');
 assert.equal(d.accept(m,reply),false);
 const next=d.select(m,ref).ticket;assert.notEqual(next.id,ticket.id);
 assert.equal(d.accept(m,reply),false);
 assert.ok(d.accept(m,{...next,coverage:'UNAVAILABLE',fields:[]}));
 m.rebind({...source,core:'next'});assert.equal(d.view(m).state,'SOURCE_CHANGED');
});
test('preflight is exact to current source, target, request and clock',()=>{
 const m=inventory();
 const descriptor={kind:'process',operation:'STOP',version:'source-v1',availability:'AVAILABLE',requiresConfirmation:true,cancellationSupported:true,expectedDisconnect:'NONE',conflictDomain:'process:a'};
 const request={id:'a1',operation:'STOP',requestKey:'stop-a',confirmed:true};
 const binding={host:'h',boot:'b',core:'c',provider:'native',incarnation:'p',domain:'host',kind:'process',targetId:'a',targetRevision:'r1',placementRevision:'p1',operation:'STOP',requestKey:'stop-a'};
 const receipt={id:'a1',binding,version:'source-v1',conflictDomain:'process:a',expectedDisconnect:'NONE',status:'READY',clock:'fixture',expires:'10'};
 const now={clock:'fixture',tick:'1'};
 assert.equal(prepareOperation(m,ref,descriptor,receipt,request,now).state,'PREPARED');
 assert.equal(prepareOperation(m,ref,descriptor,receipt,{...request,confirmed:false},now).state,'CONFIRMATION_REQUIRED');
 assert.equal(prepareOperation(m,ref,descriptor,receipt,request,{...now,tick:'10'}).state,'UNAVAILABLE');
 assert.equal(prepareOperation(m,ref,descriptor,{...receipt,binding:{...binding,requestKey:'different'}},request,now).state,'UNAVAILABLE');
 m.event(change);assert.equal(prepareOperation(m,ref,descriptor,receipt,request,now).state,'UNAVAILABLE');
 m.disconnect();assert.equal(prepareOperation(m,ref,descriptor,receipt,request,now).reason,'TARGET_NOT_CURRENT');
});
