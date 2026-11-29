import test from 'node:test';
import assert from 'node:assert/strict';
import {OperationHistory} from '../app/model/operations.mjs';
const target={host:'h',boot:'b',core:'c',provider:'native',incarnation:'i',requestKey:'stop-v1',domain:'host',kind:'process',targetId:'instance-a',targetRevision:'r1',placementRevision:'p1',operation:'STOP'};
test('duplicate request, changed target, direct final result',()=>{
 const h=new OperationHistory();assert.ok(h.request('a',target));assert.equal(h.request('a',target),false);
 assert.throws(()=>h.request('a',{...target,targetRevision:'r2'}),/CONFLICT/);
 assert.throws(()=>h.request('a',{...target,requestKey:'other-parameters'}),/CONFLICT/);
 assert.equal(h.observe('a',{...target,targetId:'instance-b'},'COMPLETED',{result:'SUCCESS'}),false);
 assert.ok(h.observe('a',target,'ACCEPTED'));assert.ok(h.observe('a',target,'DISPATCHED'));
 assert.ok(h.observe('a',target,'COMPLETED',{result:'SUCCESS',resultRevision:'r2'}));
 assert.equal(h.observe('a',target,'COMPLETED',{result:'FAILED'}),false);
 assert.equal(h.view('a').result,'UNKNOWN_FINAL_STATE');
 assert.equal(h.view('a').phase,'RECONCILE');
});
test('disconnect requires reconciliation; expected disconnect not automatic success',()=>{
 const h=new OperationHistory();h.request('a',target,'HOST_REBOOT');h.disconnect();
 assert.equal(h.view('a').phase,'RECONCILE');assert.equal(h.view('a').result,'UNKNOWN_FINAL_STATE');
 assert.equal(h.request('a',target,'HOST_REBOOT'),false);
 assert.ok(h.observe('a',target,'COMPLETED',{result:'UNKNOWN_FINAL_STATE'}));
 assert.equal(h.view('a').phase,'RECONCILE');
 assert.equal(h.observe('a',target,'COMPLETED',{result:'COMMITTED_EXPECTED_DISCONNECT'}),false);
 assert.ok(h.observe('a',target,'COMPLETED',{result:'COMMITTED_EXPECTED_DISCONNECT',reconciled:true}));
 const h2=new OperationHistory();h2.request('b',target);
 assert.equal(h2.observe('b',target,'COMPLETED',{result:'COMMITTED_EXPECTED_DISCONNECT'}),false);
});
test('bounded history does not forget pending operations',()=>{
 const h=new OperationHistory(1);h.request('a',target);assert.throws(()=>h.request('b',target),/HISTORY_FULL/);
 const v=h.view('a');v.target.targetId='wrong';assert.equal(h.view('a').target.targetId,'instance-a');
});

test('completed display records age out without discarding pending work',()=>{
 const h=new OperationHistory(2);h.request('a',target);h.request('b',target);
 h.observe('b',target,'COMPLETED',{result:'SUCCESS'});
 assert.ok(h.request('c',target));assert.equal(h.view('b'),null);
 assert.equal(h.view('a').phase,'REQUESTED');
 h.disconnect();assert.throws(()=>h.request('d',target),/HISTORY_FULL/);
 assert.equal(h.observe('b',target,'COMPLETED',{result:'SUCCESS'}),false);
});

test('source-reported conflict domains and cancellation intent stay separate from completion',()=>{
 const h=new OperationHistory();
 const p={state:'PREPARED',id:'a',binding:target,expectedDisconnect:'NONE',conflictDomain:'process:a',cancellationSupported:true};
 assert.ok(h.requestPrepared(p));assert.equal(h.requestPrepared(p),false);
 assert.throws(()=>h.requestPrepared({...p,id:'b'}),/CONFLICTING_OPERATION_PENDING/);
 assert.ok(h.observe('a',target,'ACCEPTED'));assert.ok(h.requestCancellation('a'));
 assert.equal(h.view('a').phase,'ACCEPTED');assert.equal(h.view('a').result,null);
 assert.ok(h.observe('a',target,'COMPLETED',{result:'CANCELLED'}));
 assert.ok(h.requestPrepared({...p,id:'b'}));
});
