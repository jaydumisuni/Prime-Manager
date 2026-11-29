import test from 'node:test';
import assert from 'node:assert/strict';
import {projectConstraint,projectSuspension,projectTransition} from '../app/model/resources.mjs';
const subject={host:'h',domain:'guest',subject:'work',revision:'r'};
const decimal=(value)=>({kind:'DECIMAL',unit:'BYTES',value});
test('declared constraints are not effective readback',()=>{
 const v=projectConstraint({...subject,family:'MEMORY',layer:'guest',strength:'UNKNOWN',declared:decimal('9007199254740993'),
 effective:{kind:'UNKNOWN'},contributors:[{id:'p',origin:'INHERITED',source:'host',revision:'r',value:decimal('1024')}]});
 assert.equal(v.effective.kind,'UNKNOWN');assert.equal(v.declared.value,'9007199254740993');
 assert.equal(v.contributors[0].value.value,'1024');
});
test('CPU affinity uses scalable ranges and topology revision',()=>{
 const base={...subject,family:'CPU_AFFINITY',layer:'host',strength:'HARD',declared:{kind:'UNKNOWN'},contributors:[]};
 const effective={kind:'CPU_SET',topologyRevision:'t',ranges:[[0,15],[128,255]]};
 assert.deepEqual(projectConstraint({...base,effective}).effective,effective);
 assert.throws(()=>projectConstraint({...base,effective:{...effective,ranges:[[1,8],[7,10]]}}));
});
test('remaining suspension cause is not physical resume',()=>{
 const base={...subject,effective:'SUSPENDED'};
 const cause={id:'a',source:'operator',revision:'r'};
 assert.equal(projectSuspension({...base,causes:[cause]}).requested,true);
 const v=projectSuspension({...base,causes:[]});assert.equal(v.requested,false);assert.equal(v.effective,'SUSPENDED');
});
test('source transition assessment requires complete clear information',()=>{
 const base={host:'h',revision:'r',operation:'REBOOT',source:'core',coverage:'COMPLETE',reported:'SAFE',blockers:[]};
 assert.equal(projectTransition(base).state,'SAFE');
 assert.equal(projectTransition({...base,coverage:'PARTIAL'}).state,'UNKNOWN');
 const blocker={id:'w',domain:'host',label:'work',classification:'CRITICAL',state:'ACTIVE'};
 assert.equal(projectTransition({...base,blockers:[blocker]}).state,'UNKNOWN');
 assert.equal(projectTransition({...base,reported:'BLOCKED',blockers:[blocker]}).state,'BLOCKED');
});
