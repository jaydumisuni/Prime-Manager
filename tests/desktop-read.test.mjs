import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import {mkdtemp,rm,readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {P1ReadClient} from '../app/adapters/p1-client.mjs';
import {createP1UnixReader} from '../app/adapters/p1-unix.mjs';
import {desktopProjection} from '../app/desktop/view.mjs';
const matrix=JSON.parse(await readFile(new URL('../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url)));
const h='00000000-0000-4000-8000-000000000001',i='prime.capability.v1',scope={interface:i,interface_version:'1.0',host_id:h,generation_id:'g'};
const totals={total_bytes:1000,free_bytes:400,available_bytes:350,used_bytes:600,reserved_bytes:50};
const responses={
 '/v1/versions':{interface:i,supported_versions:['1.0']},
 '/v1/host':{...scope,host:{host_id:h,host_arch:'x86_64',generation_id:'g',hardware_graph_revision:1}},
 '/v1/hardware':{...scope,graph:{schema:'prime.hardware-graph.v1',revision:1,observed_at:'fixture',inventory:{host_arch:'x86_64',cpu:{model:'contract fixture',logical_cpus:16},memory:{total_bytes:4096},usb_devices:[{kernel_name:'usb1',product:'Fixture peripheral'}]}}},
 '/v1/storage':{...scope,inventory:{schema:'prime.storage-inventory.v1',observed_at:'fixture',mounts:[{mount_id:1,mount_point:'/',filesystem_type:'ext4',filesystem_key:'root',scope:'LOCAL_PHYSICAL',capacity:totals}],local_physical_totals:totals,pressure:{state:'NORMAL'}}},
 '/v1/health':{...scope,status:'HEALTHY',observed_at:'fixture'}
};
async function fixture(fn){
 const dir=await mkdtemp(join(tmpdir(),'prime-manager-contract-')),socket=join(dir,'core.sock'),requests=[];
 const server=http.createServer((req,res)=>{
  requests.push([req.method,req.url,req.headers['prime-interface-accept']??null]);
  if(responses[req.url]){res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(responses[req.url]));}
  else{res.writeHead(503);res.end('{}');}
 });
 try{await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(socket,resolve);});return await fn(socket,requests);}
 finally{await new Promise(resolve=>server.close(resolve));await rm(dir,{recursive:true,force:true});}
}
test('real Unix HTTP transport preserves independent P1 reads against isolated fixture',()=>fixture(async(socket,requests)=>{
 const trace=[],client=new P1ReadClient(createP1UnixReader(socket,v=>trace.push(v)),500);
 try{
  const p1=await client.refresh(),v=desktopProjection(matrix,p1,{kind:'CONTRACT_FIXTURE',reads:trace});
  assert.equal(v.source.state,'CONNECTED');assert.equal(v.source.health,'HEALTHY');
  assert.equal(v.pages.Compute.rows[0].cells[1].value,'16 logical CPUs');
  assert.equal(v.pages.Storage.rows[0].detail.Available,'350 B');
  assert.equal(v.pages.Accessories.rows[0].group,'Universal Serial Bus devices');
  assert.equal(v.pages.Processes.state,'UNAVAILABLE');
  assert.equal(v.pages.Processes.rows.length,0);
  assert.ok(Object.values(v.pages).every(p=>p.actions.every(a=>!a.enabled)));
  assert.equal(requests.length,6);
  assert.ok(requests.every((r,n)=>r[0]==='GET'&&(n===0?r[2]===null:r[2]==='1.0')));
 }finally{client.close();}
}));
test('absent socket preserves 13 pages without invented observations',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'prime-manager-absent-'));
 try{
  const trace=[],c=new P1ReadClient(createP1UnixReader(join(dir,'missing.sock'),v=>trace.push(v)),200);
  const v=desktopProjection(matrix,await c.refresh(),{kind:'ABSENT_FIXTURE',reads:trace});c.close();
  assert.equal(v.source.state,'UNAVAILABLE');assert.equal(Object.keys(v.pages).length,13);
  assert.ok(v.overview.every(m=>m.value===null));
  assert.ok(Object.values(v.pages).every(p=>p.rows.length===0&&p.actions.every(a=>!a.enabled)));
  assert.equal(trace[0].error,'ENOENT');
 }finally{await rm(dir,{recursive:true,force:true});}
});
test('read transport refuses unrecognized routes and POST without connecting',async()=>{
 const reader=createP1UnixReader('/unavailable/core.sock');
 await assert.rejects(reader({method:'POST',path:'/v1/system/power'}),/UNSUPPORTED_READ/);
 await assert.rejects(reader({method:'GET',path:'/v1/processes'}),/UNSUPPORTED_READ/);
});
test('network links have link-specific columns, never socket endpoint labels',()=>{
 const p1={state:'PROJECTED',version:'1.0',host:{id:h,generation:'g',architecture:'x86_64'},capabilities:[],
  system:{state:'OBSERVED',data:{observedAt:'fixture',links:[{interface:'eth0',wireless:false,carrier:true,state:'up'}],supplies:[],thermal:[]}}};
 const v=desktopProjection(matrix,p1,{kind:'CONTRACT_FIXTURE'});
 assert.deepEqual(v.pages.Network.columns,['Interface','Wireless','Carrier','Link state']);
 assert.deepEqual(v.pages.Network.rows[0].cells.map(c=>c.value),['eth0','No','Yes','up']);
 assert.equal(v.pages.Network.deep.find(x=>x.title==='Sockets / listeners').state,'UNAVAILABLE');
});
test('capability health is presented as source status, not diagnostic causality',()=>{
 const v=desktopProjection(matrix,{state:'PROJECTED',version:'1.0',host:{id:h,generation:'g'},capabilityState:'OBSERVED',
 capabilities:[{id:'prime.exec.native',version:'1.0.0',reportedHealth:'UNKNOWN',reportedAvailability:'UNAVAILABLE'}]},{kind:'CONTRACT_FIXTURE'});
 assert.deepEqual(v.pages.Diagnostics.columns,['Capability','Reported health','Reported availability']);
 assert.equal(v.pages.Diagnostics.rows[0].cells[2].value,'UNAVAILABLE');
 assert.equal(v.pages.Diagnostics.rows[0].detail['Root cause'],undefined);
});
