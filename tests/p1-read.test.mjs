import test from 'node:test';
import assert from 'node:assert/strict';
import {selectP1Version,projectP1Reads,P1_ROUTES} from '../app/adapters/p1-read.mjs';
const interfaceName='prime.capability.v1',hostId='00000000-0000-4000-8000-000000000001';
const scoped={interface:interfaceName,interface_version:'1.0',host_id:hostId,generation_id:'g'};
const totals={total_bytes:1000,free_bytes:400,available_bytes:350,used_bytes:600,reserved_bytes:50};
const source={
 versions:{interface:interfaceName,supported_versions:['1.0']},
 host:{interface:interfaceName,interface_version:'1.0',host:{host_id:hostId,host_arch:'x86_64',generation_id:'g',hardware_graph_revision:3}},
 capabilities:{...scoped,capabilities:[]},
 hardware:{...scoped,graph:{schema:'prime.hardware-graph.v1',revision:3,observed_at:'2026-11-30T00:00:00Z',inventory:{
  host_arch:'x86_64',cpu:{model:'fixture CPU',logical_cpus:16},memory:{total_bytes:17179869184},usb_devices:[]}}},
 storage:{...scoped,inventory:{schema:'prime.storage-inventory.v1',observed_at:'2026-11-30T00:00:00Z',mounts:[
  {mount_id:2,mount_point:'/',filesystem_type:'ext4',filesystem_key:'f1',scope:'LOCAL_PHYSICAL',capacity:totals},
  {mount_id:3,mount_point:'/alias',filesystem_type:'ext4',filesystem_key:'f1',scope:'LOCAL_PHYSICAL',capacity:totals}
 ],local_physical_totals:totals,pressure:{state:'NORMAL'}}},
 health:{...scoped,status:'HEALTHY',observed_at:'2026-11-30T00:00:00Z'}
};
test('exact P1 interface intersection, no inferred version compatibility',()=>{
 assert.equal(selectP1Version(source.versions),'1.0');
 assert.equal(selectP1Version({...source.versions,supported_versions:['1.1','2.0']}),null);
 assert.equal(selectP1Version({...source.versions,supported_versions:['1.0','1.0']}),null);
 assert.equal(P1_ROUTES.hardware,'/v1/hardware');
});
test('typed projections from existing read shapes never claim live',()=>{
 const v=projectP1Reads(source);
 assert.equal(v.live,false);assert.deepEqual(v.actions,[]);
 assert.equal(v.hardware.data.logicalCpus,'16');
 assert.equal(v.storage.data.localPhysicalTotals.total_bytes,'1000');
 assert.equal(v.storage.data.mounts.length,2); // no summing duplicate filesystems
 assert.equal(v.health.data.reported,'HEALTHY');
});
test('one invalid projection does not destroy unrelated observations',()=>{
 const s=structuredClone(source);s.hardware.graph.revision=4;s.storage.inventory.mounts[0].capacity.total_bytes=9007199254740992;
 const v=projectP1Reads(s);assert.equal(v.hardware.state,'UNAVAILABLE');assert.equal(v.accessories.state,'UNAVAILABLE');
 assert.equal(v.storage.data.mounts[0].capacity,null);assert.equal(v.health.state,'OBSERVED');
 s.storage.generation_id='other';assert.equal(projectP1Reads(s).storage.state,'UNAVAILABLE');
});

test('system status only reports supplied link, battery and temperature facts',()=>{
 const s=structuredClone(source);
 s.capabilities.capabilities.push({capability_id:'prime.system.status',capability_version:'1.0.0',availability:'AVAILABLE',
  health:{status:'HEALTHY'},provider:{generation_id:'g'},placement:{host_id:hostId},
  resources:{schema:'prime.system-status.v1',observed_at:'2026-11-30T00:00:00Z',
   network_links:[{interface:'eth0',wireless:false,oper_state:'up',carrier:true}],
   power_supplies:[{kernel_name:'BAT0',capacity_percent:80}],thermal_zones:[{kernel_name:'thermal0',temperature_millicelsius:-5000}]}});
 const v=projectP1Reads(s);
 assert.equal(v.system.data.links[0].carrier,true);assert.equal(v.system.data.internetReachability,'UNKNOWN');
 assert.equal(v.system.data.thermal[0].milliCelsius,'-5000');assert.equal(v.system.data.supplies[0].percent,80);
 s.capabilities.capabilities[0].placement.host_id='other';
 assert.equal(projectP1Reads(s).system.state,'UNAVAILABLE');
});

test('capability-list failure does not blank independent source projections',()=>{
 for(const capabilities of [null,{...scoped,capabilities:[null]},{...scoped,host_id:'other',capabilities:[]}]){
  const v=projectP1Reads({...source,capabilities});
  assert.equal(v.state,'PROJECTED');assert.equal(v.capabilityState,'UNAVAILABLE');
  assert.equal(v.system.state,'UNAVAILABLE');assert.equal(v.hardware.state,'OBSERVED');
  assert.equal(v.storage.state,'OBSERVED');assert.equal(v.health.state,'OBSERVED');
 }
});
