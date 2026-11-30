import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {projectP1Details} from '../app/adapters/p1-details.mjs';
import {desktopProjection} from '../app/desktop/view.mjs';
const matrix=JSON.parse(await readFile(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url)));
const p1={state:'PROJECTED',version:'1.0',host:{id:'h',generation:'g',architecture:'x86_64'},hardware:{state:'OBSERVED',data:{revision:'1',observedAt:'t',logicalCpus:'16',processor:'CPU',memoryBytes:'4096'}},storage:{state:'OBSERVED',data:{observedAt:'t',pressure:'LOW',mounts:[{id:'1',path:'/',filesystem:'ext4',filesystemKey:'fs',scope:'LOCAL_PHYSICAL',capacity:null}]}},capabilities:[]};
const scope={interface:'prime.capability.v1',interface_version:'1.0',host_id:'h',generation_id:'g'};
const hardware={...scope,graph:{schema:'prime.hardware-graph.v1',revision:1,observed_at:'t',inventory:{
 firmware:{bios_vendor:'Vendor',bios_version:'1.0',uefi:true},
 pci_devices:[{address:'0000:00:02.0',class_family:'DISPLAY',driver:'i915'}],
 usb_devices:[{kernel_name:'1-1',product:'Peripheral',speed_mbps:'480'}],
 display_connectors:[{kernel_name:'card0-HDMI-A-1',status:'connected',modes:['1920x1080']}],
 block_devices:[{kernel_name:'nvme0n1',kind:'DISK',size_bytes:4096,read_only:false}],
 network_interfaces:[{kernel_name:'eth0',wireless:false,driver:'e1000e'}]
}}};
const storage={...scope,inventory:{schema:'prime.storage-inventory.v1',observed_at:'t',mounts:[{mount_id:1,mount_point:'/',filesystem_key:'fs',read_only:true,major_minor:'8:1',root:'/'}],
 generation_accounting:{current_generation_id:'g',current_generation_bytes:1024},pressure:{low_threshold_bytes:100}}};
test('existing P1 device, firmware, USB and mount facts become typed deep details',()=>{
 const d=projectP1Details(p1,{hardware,storage});
 assert.equal(d.hardware.find(r=>r.id==='pci:0000:00:02.0').driver,'i915');
 assert.equal(d.hardware.find(r=>r.id==='block:nvme0n1').detail.Size,'4096 B');
 assert.equal(d.usb[0].detail['Reported speed (Mb/s)'],'480');
 assert.equal(d.mounts['mount:1']['Read only'],'Yes');
 assert.equal(d.storageSummary['Current generation usage'],'1024 B');
 const v=desktopProjection(matrix,p1,{kind:'CONTRACT_FIXTURE'},d);
 assert.equal(v.pages.Hardware.deep.find(x=>x.title==='Firmware').state,'PARTIAL');
 assert.equal(v.pages.Hardware.deep.find(x=>x.title==='USB / PCIe link').facts['USB 1-1'],'480 Mb/s');
 assert.equal(v.pages.Storage.deep.find(x=>x.title==='Device health / SMART / NVMe').state,'UNAVAILABLE');
 assert.equal(v.pages.Processes.deep.find(x=>x.title==='Threads').state,'UNAVAILABLE');
});
test('wrong hardware revision or storage scope cannot become deep facts',()=>{
 const d=projectP1Details(p1,{hardware:{...hardware,graph:{...hardware.graph,revision:2}},storage:{...storage,generation_id:'other'}});
 assert.deepEqual(d.hardware,[]);assert.deepEqual(d.firmware,{});assert.deepEqual(d.storageSummary,{});
});
test('unsafe numeric sizes are omitted, duplicate device identifiers not collapsed',()=>{
 const h=structuredClone(hardware);h.graph.inventory.block_devices[0].size_bytes=9007199254740992;
 h.graph.inventory.pci_devices.push({...h.graph.inventory.pci_devices[0]});
 const d=projectP1Details(p1,{hardware:h});
 assert.equal(d.hardware.find(x=>x.id==='block:nvme0n1').detail.Size,undefined);
 assert.ok(!d.hardware.some(x=>x.id.startsWith('pci:')));
});
test('generation state requires scoped existing generation capability',()=>{
 const p={...p1,capabilityState:'OBSERVED'};
 const capabilities={...scope,capabilities:[{capability_id:'prime.generation.current',capability_version:'1.0.0',
 provider:{generation_id:'g'},placement:{host_id:'h'},availability:'AVAILABLE',resources:{state:'HEALTH_PROVING',boot_attempts_remaining:2}}]};
 assert.deepEqual(projectP1Details(p,{capabilities}).generation,{state:'HEALTH_PROVING',bootAttempts:'2'});
 assert.equal(projectP1Details(p,{capabilities:{...capabilities,host_id:'other'}}).generation,null);
});
