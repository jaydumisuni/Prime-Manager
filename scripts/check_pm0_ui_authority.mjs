// Static conformance of the immutable approved UI, not an authority resolver.
import fs from 'node:fs';
import vm from 'node:vm';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
const raw=fs.readFileSync(new URL('../Resources/ui-pack/Prime-Manager-UI-v2.html',import.meta.url));
const matrix=JSON.parse(fs.readFileSync(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url)));
assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),matrix.ui_sha256);
assert.equal(matrix.ui_sha256,'ed4dc403a9fbe9ee2a2ca391e5bb797fa9177ad6a0ea858df325c09741283df1');
const lines=raw.toString('utf8').split('\n');
const start=lines.findIndex(l=>l.startsWith('const workloads='));
const end=lines.findIndex(l=>l.startsWith('const $='));
assert.ok(start>=0&&end>start);
// Evaluate only the digest-pinned data declarations from our approved fixture.
const data=JSON.parse(vm.runInNewContext(lines.slice(start,end).join('\n').split('function renderAccessoryTree')[0]+
  '\nJSON.stringify(Object.fromEntries(Object.entries(D).map(([k,d])=>[k,{column:d.cols,inspector:d.props,metric:d.metrics?.map(m=>m[0])||[],action:d.actions}])))',Object.create(null),{timeout:100}));
const key=(p,k,l)=>JSON.stringify([p,k,l]);
const expected=new Set();
for(const [p,groups] of Object.entries(data))for(const [kind,labels] of Object.entries(groups))for(const label of labels)expected.add(key(p,kind,label));
assert.equal(matrix.source_binding_scope,'PRIME_ADAPTER_HISTORICAL');
const actual=new Set();
for(const row of matrix.features){
 const k=key(row.surface,row.kind,row.label);assert.ok(!actual.has(k),'duplicate '+k);actual.add(k);
 const f=matrix.families[row.family];assert.ok(f,'missing authority '+k);
 for(const prop of ['owner','capability','version','schema','qualification','fallback'])assert.ok(f[prop],prop+' '+k);
 for(const prop of ['evidence','phase','operation','mode'])assert.ok(row[prop],prop+' '+k);
 assert.ok(['PM1','PM2','PM3','PM4','PM5'].includes(row.phase));
 assert.ok(['read','effect','request','local'].includes(row.mode));
 assert.equal(row.permission,undefined);
 assert.notEqual(row.surface,'Security');
 assert.notEqual(row.family,'security');
 assert.equal(row.evidence,row.mode==='local'?'PRESENTATION_ONLY':'UPSTREAM_CONTRACT_PENDING');
 for(const k of ['disclosure_key','descriptor_binding','candidate_wire_field','authorization_boundaries'])assert.equal(row[k],undefined);
 assert.equal(row.native_binding.family,row.family);
 assert.equal(row.native_binding.scope,'STANDALONE_LINUX_FIRST');
 assert.equal(row.native_binding.status,row.mode==='local'?'LOCAL_PRESENTATION':'IMPLEMENTATION_REQUIRED');
 assert.equal(row.native_binding.live,false);
 assert.ok(f.native_provider.owner);
 assert.equal(f.native_provider.scope,'STANDALONE_LINUX_FIRST');
 const binding=row.source_binding;
 assert.ok(binding);
 if(binding.status==='P1_PROJECTION_ONLY'){
   assert.equal(row.mode,'read');assert.equal(binding.interface,'prime.capability.v1');
   assert.equal(binding.version,'1.0');assert.ok(['/v1/host','/v1/hardware','/v1/storage','/v1/capabilities'].includes(binding.route));
   assert.ok(binding.source_field&&binding.model_field);
 }else assert.equal(binding.status,row.mode==='local'?'LOCAL_PRESENTATION':'UPSTREAM_PENDING');
 assert.equal(row.live,false);
}
const excluded=new Set(matrix.historical_reference_exclusions.map(r=>key(r.surface,r.kind,r.label)));
const historicalExcluded=new Set([...expected].filter(k=>{const [p,kind,l]=JSON.parse(k);return p==='Security'||(p==='Workloads'&&kind==='inspector'&&l==='Protection')||(p==='Logs & Audit'&&kind==='inspector'&&l==='Disclosure');}));
assert.deepEqual([...excluded].sort(),[...historicalExcluded].sort());
for(const k of excluded){assert.ok(expected.has(k));assert.ok(!actual.has(k));expected.delete(k);}
assert.deepEqual([...actual].sort(),[...expected].sort());
assert.equal(Object.keys(data).length,14);
assert.equal(matrix.status,'CANDIDATE_NOT_ADMITTED');
assert.equal(matrix.families.security,undefined);
assert.ok(matrix.additional_surfaces.every(r=>r.owner&&r.capability&&r.evidence&&r.fallback&&r.phase&&r.permission===undefined));
assert.ok(matrix.additional_surfaces.every(r=>r.native_binding.scope==='STANDALONE_LINUX_FIRST'&&r.native_binding.live===false));
console.log('PASS:',Object.keys(data).length-1,'functional pages,',actual.size,'active fields/controls;',excluded.size,'historical reference-only fields; all non-live');
