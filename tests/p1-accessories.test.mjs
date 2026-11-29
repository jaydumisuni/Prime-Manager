import test from 'node:test';
import assert from 'node:assert/strict';
import {projectP1Accessories} from '../app/renderer/p1-accessories.mjs';
const wire={interface:'prime.capability.v1',interface_version:'1.0'};
const host={...wire,host:{host_id:'fixture-host',generation_id:'g1'}};
const inventory={input_devices:[{kernel_name:'event1',name:'Keyboard'},{kernel_name:'event2',name:'Mouse'}],
 usb_devices:[{kernel_name:'1-1',product:'Receiver'}],network_interfaces:[{kernel_name:'eth0',driver:'e1000'}],
 block_devices:[{kernel_name:'sda',removable:false},{kernel_name:'sdb',removable:true}]};
const graph={...wire,host_id:'fixture-host',generation_id:'g1',graph:{schema:'prime.hardware-graph.v1',inventory}};
const group=(p,n)=>p.classes.find(x=>x.name===n);
test('separate device classes; no classification by marketing name',()=>{
 const p=projectP1Accessories(host,graph);
 for(const n of ['Keyboards','Mice and other pointing devices','Human Interface Devices']) assert.deepEqual(group(p,n).devices,[]);
 assert.equal(group(p,'Other devices').devices.length,2);
 assert.equal(group(p,'Universal Serial Bus devices').devices.length,1);
 assert.equal(group(p,'Disk drives').devices.length,1);
 assert.equal(p.completeness,'PARTIAL'); assert.equal(p.live,false);
 assert.deepEqual(p.actions,[]);
});
test('unknown and missing inventory never become complete',()=>{
 const p=projectP1Accessories(host,{...graph,graph:{...graph.graph,inventory:{}}});
 assert.equal(p.completeness,'PARTIAL'); assert.ok(p.limitations.length>1);
});
test('foreign generation and malformed devices rejected',()=>{
 assert.equal(projectP1Accessories(host,{...graph,generation_id:'g2'}).reason,'HOST_OR_GENERATION_MISMATCH');
 for(const input_devices of [[null],[{kernel_name:'event1'},{kernel_name:'event1'}],{}]){
  const p=projectP1Accessories(host,{...graph,graph:{...graph.graph,inventory:{...inventory,input_devices}}});
  assert.equal(p.state,'UNAVAILABLE'); assert.deepEqual(p.actions,[]);
 }
});
test('fixture identifiers are not action targets and extra fields do not pass through',()=>{
 const p=projectP1Accessories(host,{...graph,graph:{...graph.graph,inventory:{usb_devices:[{kernel_name:'1-2',product:'Example',secret:'private'}]}}});
 const d=group(p,'Universal Serial Bus devices').devices[0];
 assert.equal(d.stableTarget,false); assert.equal(d.actionAvailable,false); assert.equal(JSON.stringify(p).includes('private'),false);
});
