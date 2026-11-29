import test from 'node:test';
import assert from 'node:assert/strict';
import {projectP1Fixture} from '../app/renderer/p1-preview.mjs';
const base={interface:'prime.capability.v1',interface_version:'1.0'};
const host={...base,host:{host_id:'00000000-0000-4000-8000-000000000001',host_arch:'x86_64',generation_id:'fixture'}};
const descriptor={capability_id:'prime.system.status',capability_version:'1.0.0',availability:'AVAILABLE',health:{status:'HEALTHY'},resources:{sensitive:'must not be projected'},permissions:['root']};
const caps={...base,host_id:host.host.host_id,generation_id:'fixture',capabilities:[descriptor]};
test('sanitized presentation only; available does not enable action',()=>{
 const p=projectP1Fixture(host,caps);
 assert.equal(p.state,'PREVIEW'); assert.equal(p.live,false); assert.deepEqual(p.actions,[]);
 assert.equal(p.capabilities[0].actionAvailable,false);
 assert.equal(JSON.stringify(p).includes('must not be projected'),false);
 assert.equal(JSON.stringify(p).includes('permissions'),false);
});
test('mixed host or generation rejected',()=>{
 for(const change of [{host_id:'wrong'},{generation_id:'other'}]) assert.equal(projectP1Fixture(host,{...caps,...change}).state,'UNAVAILABLE');
});
test('unsupported version is unavailable',()=>assert.equal(projectP1Fixture({...host,interface_version:'2.0'},caps).reason,'INCOMPATIBLE_INTERFACE'));
test('duplicates and invalid descriptors rejected',()=>{
 for(const capabilities of [[descriptor,descriptor],[{...descriptor,availability:'MAYBE'}],[null]]) assert.equal(projectP1Fixture(host,{...caps,capabilities}).state,'UNAVAILABLE');
});
test('absent observation never produces a healthy host',()=>{
 assert.equal(projectP1Fixture(null,null).live,false);
 assert.equal(projectP1Fixture(host,{...caps,capabilities:null}).state,'UNAVAILABLE');
});
