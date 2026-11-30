import {applyManagedInventory} from './managed-view.mjs';
// Actual desktop presentation over existing P1 read projections.
// Every absent capability is visibly unavailable, never a demo value.
const cell=(value)=>value===null||value===undefined?{value:null,state:'UNAVAILABLE'}:{value,state:'SOURCE_REPORTED'};
const fields=(matrix,page,kind)=>matrix.features.filter(f=>f.surface===page&&f.kind===kind);
const value=(root,path)=>path.includes('[]')?null:path.split('.').reduce((v,k)=>v&&Object.hasOwn(v,k)?v[k]:null,root);
const row=(id,values,detail={},group=null)=>({id,cells:values.map(cell),detail,group});
const from=(x)=>x?.state==='OBSERVED'?x.data:null;
const capacity=(v)=>v===null||v===undefined?null:typeof v==='string'&&/^\d+$/.test(v)?v+' B':null;
const label=(v)=>v===true?'Yes':v===false?'No':v??null;
export const DEEP=Object.freeze({
 Processes:['Threads','Open files / deleted-open files','Memory maps','Working directory','Sockets / listeners','Detailed I/O','Page faults / context switches','Swap / limits','OOM / crash history','GPU engines / VRAM','Network attribution'],
 Workloads:['CPU quota / weight / affinity','Memory / swap','Task count / runtime','I/O weight / bandwidth','Storage quota','GPU controls','Network controls'],
 Services:['Dependencies / failure graph','Activation history','Resource attribution'],
 Automation:['Boot / login activation','Event / scheduled activation','On-demand activation','Startup resource impact'],
 Storage:['Device health / SMART / NVMe','Wear','Ownership / open-deleted storage'],
 Network:['Sockets / listeners','Connections / attribution','Network policy'],
 Hardware:['USB / PCIe link','Firmware','Battery cycles / fan state','Assignment / passthrough','Throttle / constraints']
});
export function desktopProjection(matrix,p1,transport,details={},managed=null){
 const connected=p1?.state==='PROJECTED';
 const h=connected?from(p1.hardware):null,s=connected?from(p1.storage):null,sys=connected?from(p1.system):null,health=connected?from(p1.health):null;
 const pages={};
 for(const page of new Set(matrix.features.map(f=>f.surface))){
  const metrics=fields(matrix,page,'metric').map(f=>{
   let v=connected&&f.source_binding?.status==='P1_PROJECTION_ONLY'?value(p1,f.source_binding.model_field):null;
   if(Array.isArray(v))v=null;
   if(page==='Storage'&&['Capacity','Used','Available'].includes(f.label))v=capacity(v);
   return {label:f.label,...cell(v)};
  });
  pages[page]={columns:fields(matrix,page,'column').map(f=>f.label),metrics,rows:[],inspector:fields(matrix,page,'inspector').map(f=>f.label),
   actions:fields(matrix,page,'action').map(f=>({label:f.label,operation:f.operation,enabled:false,reason:'No connected source operation interface'})),
   deep:(DEEP[page]??[]).map(title=>({title,state:'UNAVAILABLE',reason:'Source does not expose this detail through the current P1 interface'})),
   state:'UNAVAILABLE',note:'No source inventory supplied'};
 }
 function populate(page,rows,note){
  if(new Set(rows.map(r=>r.id)).size!==rows.length){pages[page].note='Conflicting source row identities';return;}
  pages[page].rows=rows;pages[page].state='PARTIAL';pages[page].note=note;
 }
 if(h){
  const hw=[];
  for(const [id,title,v,detail] of [
   ['cpu','Processor',h.processor,{'Logical CPUs':h.logicalCpus,'Architecture':h.architecture}],
   ['memory','Physical memory',capacity(h.memoryBytes),{'Observed at':h.observedAt}],
   ['system','System',h.system,{'Board':h.board,'Firmware':h.firmware}],
   ['board','Board',h.board,{'Firmware':h.firmware}]
  ])if(v!==null&&v!==undefined)hw.push(row(id,[title,v,null],{...detail,'Source revision':h.revision,'Observed at':h.observedAt}));
  for(const v of details.hardware??[])hw.push(row(v.id,[v.title,v.identity,v.driver],v.detail));
  if(Object.keys(details.firmware??{}).some(k=>!['Observed at','Source revision'].includes(k)))hw.push(row('firmware',['Firmware',details.firmware['Firmware version']??null,null],details.firmware));
  populate('Hardware',hw,'P1 hardware graph; partial projection');
  populate('Compute',[
   row('cpu',['CPU',h.logicalCpus===null?null:h.logicalCpus+' logical CPUs',null],{'Processor':h.processor,'Accounting domain':'Host','Observed at':h.observedAt}),
   row('memory',['Physical RAM',capacity(h.memoryBytes),null],{'Accounting domain':'Host','Observed at':h.observedAt})
  ],'Capacity only; no utilization source');
 }
 if(s){
  populate('Storage',s.mounts.map(m=>row('mount:'+m.id,[m.path,m.filesystem,capacity(m.capacity?.used_bytes)],{
   'Mount':m.path,'File system':m.filesystem,'Scope':m.scope,'Filesystem identity':m.filesystemKey,
   'Capacity':capacity(m.capacity?.total_bytes),'Used':capacity(m.capacity?.used_bytes),'Free':capacity(m.capacity?.free_bytes),
   'Available':capacity(m.capacity?.available_bytes),'Reserved':capacity(m.capacity?.reserved_bytes),'Observed at':s.observedAt,...(details.mounts?.['mount:'+m.id]??{})
  })),'Mount aliases are not summed; totals are source reported');
 }
 if(connected&&p1.accessories?.state==='PREVIEW'){
  populate('Accessories',p1.accessories.classes.flatMap(g=>g.devices.map(d=>row(d.fixtureKey,[d.label,null,d.driver,null],
   {'Classification':g.name,'Enumeration':'PARTIAL','Source':d.classificationEvidence,'Driver':d.driver,...(details.accessories?.[d.fixtureKey]??{})},g.name))),
   'Partial hardware enumeration; input-device logical class not inferred');
  pages.Accessories.groups=p1.accessories.classes.map(g=>g.name);
 }
 // Link inventory and connection inventory are different views. Never place
 // interface identities under socket endpoint or process column labels.
 pages.Network.columns=['Interface','Wireless','Carrier','Link state'];
 if(sys){
  populate('Network',sys.links.map(l=>row('link:'+l.interface,[l.interface,label(l.wireless),label(l.carrier),l.state],{'Interface':l.interface,'Carrier':label(l.carrier),'Wireless':label(l.wireless),'Observed at':sys.observedAt})),
   'Link facts only; process/socket attribution and internet reachability unavailable');
  populate('Power',[
   ...sys.supplies.map(p=>row('supply:'+p.name,[p.name,p.percent===null?p.status:p.percent+'%',p.online===null?null:label(p.online)],{'Energy source':p.type,'Battery':p.percent===null?null:p.percent+'%','Observed at':sys.observedAt})),
   ...sys.thermal.map(t=>row('thermal:'+t.name,[t.name,t.milliCelsius===null?null:t.milliCelsius+' m°C',null],{'Sensor type':t.type,'Observed at':sys.observedAt}))
  ],'Source-reported power supplies and thermal sensors; no power mutation');
 }
 if(h&&Object.keys(details.firmware??{}).some(k=>k!=='Observed at'&&k!=='Source revision')){
  const deep=pages.Hardware.deep.find(x=>x.title==='Firmware');
  Object.assign(deep,{state:'PARTIAL',reason:'Source-reported firmware facts',facts:details.firmware});
 }
 if(h&&details.usb?.some(x=>x.detail['Reported speed (Mb/s)']!==undefined)){
  const deep=pages.Hardware.deep.find(x=>x.title==='USB / PCIe link');
  Object.assign(deep,{state:'PARTIAL',reason:'USB speeds supplied; negotiated PCIe lane data unavailable',
   facts:Object.fromEntries(details.usb.filter(x=>x.detail['Reported speed (Mb/s)']!==undefined).map(x=>[x.title,x.detail['Reported speed (Mb/s)']+' Mb/s']))});
 }
 if(s&&Object.keys(details.storageSummary??{}).length){
  pages.Storage.deep.unshift({title:'Mount accounting / generation usage',state:'PARTIAL',reason:'Source-reported mount accounting; SMART/wear are separate',facts:details.storageSummary});
 }
 if(connected)applyManagedInventory(pages,managed,p1.host);
 if(connected&&p1.capabilityState==='OBSERVED'){
  populate('Diagnostics',p1.capabilities.map(c=>row('cap:'+c.id,[c.id,c.reportedHealth,c.reportedAvailability],
   {'Source':'Prime capability descriptor','Capability version':c.version,'Reported availability':c.reportedAvailability,
    'Reported health':c.reportedHealth})),
   'Capability status, not inferred root-cause findings');
  pages.Diagnostics.columns=['Capability','Reported health','Reported availability'];
 }
 const overview=[
  {label:'CPU',...cell(null),note:'Utilization unavailable'},
  {label:'Memory',...cell(capacity(h?.memoryBytes)),note:'Physical capacity, not usage'},
  {label:'Storage',...cell(capacity(s?.localPhysicalTotals?.used_bytes)),note:'Source-reported used bytes'},
  {label:'Swap',...cell(null),note:'Usage unavailable'},
  {label:'GPU',...cell(null),note:'Utilization unavailable'},
  {label:'Temperature',...cell(null),note:'See Power for individual sensors'}
 ];
 const failedRead=transport?.reads?.find(r=>r.path==='/v1/versions');
 const reason=failedRead?.error==='ENOENT'?'Core socket not present':failedRead?.error==='ECONNREFUSED'?'Core socket not accepting connections':failedRead?.status===404?'Endpoint is not a P1 Core':failedRead?.error??p1?.reason??'NO_RESPONSE';
 const source={state:connected?'CONNECTED':'UNAVAILABLE',reason:connected?null:reason,
  host:connected?p1.host:null,version:connected?p1.version:null,health:health?.reported??null,healthObservedAt:health?.observedAt??null,limitations:details.sourceLimits??[],generation:details.generation??null,
  transport,capabilities:connected?p1.capabilities:[]};
 return {schema:'manager.desktop.view.v1',source,pages,overview,receivedAt:new Date().toISOString(),
  history:['CPU usage','Memory usage','Disk I/O','Network'].map(label=>({label,state:'UNAVAILABLE'}))};
}
