import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {nativeView} from '../app/providers/linux-view.mjs';
const matrix=JSON.parse(await readFile(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url),'utf8'));
const id='process:fixture:123:100';
const input={
 schema:'manager.native.linux.v1',boot:'fixture',machine_id:'test-host',hostname:'fixture-host',os:'Linux',kernel:'test',architecture:'x86_64',
 processes:[{id,pid:123,ppid:1,name:'worker',rss:'9007199254740993',start:'100',ticks:'9007199254740993',virtual:'1000',state:'S',cgroup:'/test.scope',threads:1}],
 process_coverage:'PARTIAL',cpu:{cpu:['500','300']},clock_ticks:100,monotonic_ns:'1000',
 memory_kib:{MemTotal:1000,MemAvailable:250,SwapTotal:100,SwapFree:25},
 services:[{id:'service:user:test.service',name:'test.service',scope:'user',load:'loaded',active:'active',sub:'running',target:'service:fixture:user:test.service:revision',facts:{MainPID:'123'}}],
 service_coverage:{system:false,user:true},activation:[],hardware:[],accessories:[],network:[],power:[],mounts:[],disk_sectors:{}
};
test('native source presents shared pages without Prime-specific data or socket',()=>{
 const v=nativeView(matrix,input);
 assert.equal(v.source.transport.kind,'LINUX_NATIVE');
 assert.equal(v.source.host.generation,'fixture');
 assert.equal(Object.keys(v.pages).length,13);
 assert.equal(v.pages.Processes.rows[0].cells[3].value,'9007199254740993 B');
 assert.equal(v.pages.Processes.rows[0].nativeTarget,id);
 assert.equal(v.pages.Workloads.rows[0].cells[0].value,'/test.scope');
 assert.equal(v.pages.Services.rows[0].nativeKind,'service');
 assert.equal(v.pages.Services.rows[0].detail.MainPID,'123');
 assert.equal(v.pages.Services.metrics.find(x=>x.label==='System running').value,null);
 assert.equal(v.overview[1].value,'768000 B');
 assert.equal(v.overview[0].value,null);
 assert.equal(v.nativeSample.processes[id],'9007199254740993');
 assert.ok(v.pages.Processes.actions.every(x=>!x.enabled));
});
test('native source does not treat empty optional hardware as a measurement',()=>{
 const v=nativeView(matrix,input);
 assert.equal(v.overview.find(x=>x.label==='GPU').value,null);
 assert.equal(v.overview.find(x=>x.label==='Storage').value,null);
 assert.throws(()=>nativeView(matrix,{...input,boot:null}),/INVALID_NATIVE_SNAPSHOT/);
});

test('service-backed workloads expose only the supplied native unit and resource scope',()=>{
 const input2=structuredClone(input);
 input2.services[0].facts.ControlGroup='/test.scope';
 input2.services[0].freezer=true;
 input2.services[0].resource_choices=[{property:'TasksMax',label:'Tasks',current:'32'}];
 const v=nativeView(matrix,input2);
 const r=v.pages.Workloads.rows[0];
 assert.equal(r.nativeKind,'workload');assert.equal(r.nativeTarget,input2.services[0].target);
 assert.equal(r.freezer,true);assert.equal(r.resourceChoices[0].property,'TasksMax');
 input2.services.push({...input2.services[0],id:'different'});
 assert.equal(nativeView(matrix,input2).pages.Workloads.rows[0].nativeTarget,null);
});

test('native hotplug observations preserve independent device-instance identities',()=>{
 const a=structuredClone(input),b=structuredClone(input);
 a.accessories=[{id:'USB:1-1',label:'First device',kind:'USB',driver:null,instance:'first',facts:{}}];
 b.accessories=[{id:'USB:1-1',label:'Replacement',kind:'USB',driver:null,instance:'second',facts:{}}];
 const before=nativeView(matrix,a),after=nativeView(matrix,b);
 assert.equal(before.pages.Accessories.rows[0].id,after.pages.Accessories.rows[0].id);
 assert.notEqual(before.pages.Accessories.rows[0].sourceInstance,after.pages.Accessories.rows[0].sourceInstance);
 assert.equal(nativeView(matrix,input).pages.Accessories.rows.length,0);
});

test('startup inventory distinguishes trigger type and current native service authority',()=>{
 const x=structuredClone(input);
 x.activation=[{id:'startup:user:test.service',name:'test.service',scope:'user',state:'enabled'},
 {id:'startup:user:test.timer',name:'test.timer',scope:'user',state:'enabled',target:'activation:fixture:user:test.timer:revision',facts:{Triggers:'test.service',ActiveState:'active'}}];
 const [svc,timer]=nativeView(matrix,x).pages.Automation.rows;
 assert.equal(svc.nativeTarget,x.services[0].target);
 assert.equal(svc.detail['Startup cost'],null);
 assert.equal(timer.cells[3].value,'Timer / scheduled');
 assert.equal(timer.nativeTarget,'activation:fixture:user:test.timer:revision');
 assert.equal(timer.nativeKind,'activation');
 assert.equal(timer.detail.Triggers,'test.service');
 assert.match(svc.cells[3].value,/not inferred/);
});

test('block and PCI inspection is device-bound, mount capacity is not aggregated',()=>{
 const x=structuredClone(input);
 x.hardware=[{id:'Block:sdz',kind:'Block',label:'sdz',instance:'disk1',detail_target:'device:fixture:Block:sdz:revision',facts:{'Size (512-byte sectors)':'4096'}},
 {id:'PCI:0000:00:01.0',kind:'PCI',label:'0000:00:01.0',instance:'pci1',detail_target:'device:fixture:PCI:0000:00:01.0:revision',facts:{}}];
 x.mounts=[{id:'mount:1',path:'/',filesystem:'ext4',capacity:{used:'50',total:'100',available:'50'}}];
 const v=nativeView(matrix,x);
 const disk=v.pages.Storage.rows.find(x=>x.id==='Block:sdz');
 assert.equal(disk.nativeKind,'device');
 assert.equal(disk.nativeTarget,x.hardware[0].detail_target);
 assert.equal(disk.cells[2].value,null);
 assert.equal(v.overview[2].value,'50 B');
 assert.equal(v.pages.Hardware.rows[1].nativeKind,'device');
 assert.equal(v.pages.Storage.rows[0].nativeTarget,undefined);
});

test('host chassis context distinguishes desktop expectation from actual battery observation',()=>{
 const x=structuredClone(input);
 x.host_platform={chassis_code:'3',chassis_type:'Desktop',facts:{Product:'HP fixture'},battery_observation:'NONE_OBSERVED',battery_expectation:'Not normally expected for this chassis'};
 const v=nativeView(matrix,x);
 assert.equal(v.pages.Hardware.rows[0].detail['Reported chassis type'],'Desktop');
 assert.equal(v.pages.Power.rows[0].cells[1].value,'No OS-visible battery reported');
 x.host_platform.battery_observation='OS_VISIBLE';
 assert.equal(nativeView(matrix,x).pages.Power.rows[0].cells[1].value,'Battery reported by OS');
 assert.equal(v.pages.Power.rows[0].nativeTarget,undefined);
});
