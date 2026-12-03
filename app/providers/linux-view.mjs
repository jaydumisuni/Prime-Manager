import {desktopProjection} from '../desktop/view.mjs';
const cell=value=>({value:value??null,state:value==null?'UNAVAILABLE':'SOURCE_REPORTED'});
const row=(id,values,detail={},group=null)=>({id,cells:values.map(cell),detail,group});
const deviceRow=(device,values,detail,group=null)=>({...row(device.id,values,detail,group),sourceInstance:device.instance??null,deviceObservation:true,nativeTarget:device.detail_target??null,nativeKind:device.detail_target?"device":null});
const bytes=n=>n==null?null:String(n)+' B';
const kib=n=>Number.isSafeInteger(n)&&n>=0?bytes(n*1024):null;
const kv=o=>Object.fromEntries(Object.entries(o??{}).filter(([,v])=>v!=null));
export function nativeView(matrix,s){
 if(s?.schema!=='manager.native.linux.v1'||!s.boot||!Array.isArray(s.processes))throw Error('INVALID_NATIVE_SNAPSHOT');
 const v=desktopProjection(matrix,null,{kind:'LINUX_NATIVE'});
 v.source={state:'CONNECTED',version:'linux-native.v1',health:null,host:{id:s.machine_id??s.hostname,generation:s.boot,architecture:s.architecture},
  hostname:s.hostname,os:s.os,kernel:s.kernel,uptime:s.uptime?.[0]??null,reason:'Native Linux sources; independent observations',transport:{kind:'LINUX_NATIVE'}};
 const p=v.pages;
 const fill=(name,columns,rows,note,state='PARTIAL')=>Object.assign(p[name],{columns,rows,note,state});
 const metric=(name,label,value,note)=>({label,...cell(value),note});
 const set=(name,values)=>{p[name].metrics=p[name].metrics.map(m=>({...m,...cell(values[m.label])}));};
 for(const page of Object.values(p)){
  page.note='Native source capability not yet supplied';
  page.deep=page.deep.map(x=>({...x,reason:'Native detail unavailable until supplied'}));
  page.actions=page.actions.map(x=>({...x,reason:'Native typed operation not implemented'}));
 }
 const proc=s.processes;
 fill('Processes',['Process','PID','Parent PID','RSS','State'],proc.map(x=>({
  ...row(x.id,[x.name,x.pid,x.ppid,bytes(x.rss),x.state],kv({'Process instance':x.id,'Executable':x.executable,'Owner':x.owner,'UID':x.uid,
   'Cgroup':x.cgroup,'Thread count':x.threads,'Nice':x.nice,'Affinity':x.affinity,'Start ticks':String(x.start),'CPU ticks':String(x.ticks),
   'Virtual memory':bytes(x.virtual),'Swap':kib(x.swap)})),nativeTarget:x.id,nativeRevision:x.action_revision??null,nativeKind:'process'
 })), 'Linux procfs; PID plus boot and start ticks identify an instance',s.process_coverage);
 const services=s.services??[],activation=s.activation??[];
 const managedGroups=new Map();
 for(const service of services)if(service.target&&service.facts?.ControlGroup){
  const group=service.facts.ControlGroup;
  managedGroups.set(group,managedGroups.has(group)?null:service);
 }
 const groups=new Map();
 for(const x of proc)if(x.cgroup){
  if(!groups.has(x.cgroup))groups.set(x.cgroup,[]);
  groups.get(x.cgroup).push(x);
 }
 const workloads=[...groups].map(([name,members])=>({...row('cgroup:'+name,[name,'Linux cgroup',null,members.length+' visible processes'],
  {'Native cgroup':name,'Visible members':members.length,'Member PIDs':members.slice(0,128).map(x=>x.pid).join(', '),
   'Accounting':'Shared resident pages may overlap; no aggregate RSS inferred',
   'Supervision':managedGroups.get(name)?.name??'No matching service descriptor'}),
   nativeTarget:managedGroups.get(name)?.target??null,nativeKind:'workload',freezer:managedGroups.get(name)?.freezer??false,
   resourceChoices:managedGroups.get(name)?.resource_choices??[],
   deep:managedGroups.get(name)?.resource_local?[{title:'Local cgroup constraints',state:'PARTIAL',reason:'Source-reported local kernel constraints',facts:managedGroups.get(name).resource_local}]:[]}));

 fill('Workloads',['Workload hierarchy','Runtime','PID','State'],workloads,'Native cgroup membership; service-backed workloads support typed lifecycle and resource controls');
 fill('Overview',['Workload / process','PID','Owner','CPU','RAM','I/O','Type','State'],proc.map(x=>({
  ...row(x.id,[x.name,x.pid,x.owner,null,bytes(x.rss),null,'Process',x.state],kv({'Executable':x.executable,'Cgroup':x.cgroup,'Owner':x.owner,'PID':x.pid,'Threads':x.threads})),nativeTarget:x.id,nativeRevision:x.action_revision??null,nativeKind:'process'
 })), 'Live native process inventory; rates require successive samples',s.process_coverage);
 fill('Services',['Service','Scope','Load','State'],services.map(x=>({...row(x.id,[x.name,x.scope,x.load,x.active+'/'+x.sub],
  kv({Description:x.description,Scope:x.scope,'Native active state':x.active,'Native substate':x.sub,...x.facts})),nativeTarget:x.target??null,nativeKind:'service',freezer:x.freezer??false,resourceChoices:x.resource_choices??[],deep:x.resource_local?[{title:'Local cgroup constraints',state:'PARTIAL',reason:'Local kernel constraints; ancestor constraints may be stronger',facts:x.resource_local}]:[]})), 'Loaded systemd services; system and user scopes are independent');
 const loadedServices=new Map(services.map(x=>[x.scope+':'+x.name,x]));
 fill('Automation',['Automation','Scope','Unit file state','Activation type'],activation.map(x=>{
  const svc=loadedServices.get(x.scope+':'+x.name),f=svc?.facts??x.facts??{};
  const type=x.name.endsWith('.timer')?'Timer / scheduled':x.name.endsWith('.socket')?'Socket / event':x.name.endsWith('.path')?'Path / event':'Service / activation route not inferred';
  return {...row(x.id,[x.name,x.scope,x.state,type],{'Unit file state':x.state,'Activation type':type,
   'Manager scope':x.scope,'Loaded state':svc?.active??f.ActiveState??null,'Definition':f.FragmentPath??null,'Triggers':f.Triggers??null,
   'Change authority':svc?.target||x.target?'Native systemd operations; OS authorization applies':'No current native action token',
   'Startup cost':null}),nativeTarget:svc?.target??x.target??null,nativeKind:x.name.endsWith('.service')?'service':'activation',freezer:svc?.freezer??false,resourceChoices:svc?.resource_choices??[]};
 }), 'Native systemd unit-file state; enablement alone does not prove boot/login activation. Select loaded service for accounting and activation details. Cron and desktop startup sources not yet integrated');
 set('Services',{'User running':s.service_coverage?.user?services.filter(x=>x.scope==='user'&&x.active==='active').length:null,
 'System running':s.service_coverage?.system?services.filter(x=>x.scope==='system'&&x.active==='active').length:null,
 'Failed workers':s.service_coverage?.system&&s.service_coverage?.user?services.filter(x=>x.active==='failed').length:null});
 set('Processes',{'Processes':proc.length,'Zombie processes':proc.filter(x=>x.state==='Z').length,'Logical CPUs':s.logical_cpus});
 fill('Compute',['Resource','Capacity','Utilization'],[
 row('cpu',['CPU',s.logical_cpus==null?null:s.logical_cpus+' logical CPUs',null],{Processor:s.cpu_model}),
 row('memory',['Physical RAM',kib(s.memory_kib?.MemTotal),null],{'Available':kib(s.memory_kib?.MemAvailable)}),
 row('swap',['Swap',kib(s.memory_kib?.SwapTotal),null],{'Free':kib(s.memory_kib?.SwapFree)}),
 ...Object.entries(s.pressure??{}).filter(([k])=>['cpu','memory','io'].includes(k)).map(([k,values])=>row('pressure:'+k,[k.toUpperCase()+' pressure',null,values?.some?.avg10==null?null:values.some.avg10+'%'],{'Source':'Linux PSI; some stalled time, 10-second average',...kv(values.some),'Full stalled time avg10':values.full?.avg10??null})),
 ...(s.hardware??[]).filter(x=>x.kind==='Display'&&/^card[0-9]+$/.test(x.label)&&x.facts?.['GPU driver']).map(x=>deviceRow(x,[x.label,'GPU frequency',x.facts?.['Actual GPU frequency (MHz)']==null?null:x.facts['Actual GPU frequency (MHz)']+' MHz'],kv(x.facts)))
 ],'CPU utilization requires two samples; physical RAM uses MemAvailable');
 set('Compute',{'Processor':s.cpu_model,'Logical CPUs':s.logical_cpus,'RAM available':kib(s.memory_kib?.MemAvailable)});
 fill('Hardware',['Component','Identity','Driver / capability'],(s.hardware??[]).map(x=>deviceRow(x,[x.kind,x.label,x.driver],kv(x.facts))), 'Native sysfs observations');
 const platform=s.host_platform;
 if(platform){
  p.Hardware.rows.unshift(row('host:platform',['Host platform',platform.facts?.Product??null,platform.chassis_type??null],{
   ...kv(platform.facts),'Reported chassis type':platform.chassis_type??null,
   'SMBIOS chassis code':platform.chassis_code??null,'Source':platform.source??null
  }));
 }
 set('Hardware',{'Platform':s.os,'Architecture':s.architecture});
 const classes={USB:'Universal Serial Bus devices',Input:'Input devices (unclassified)'};
 fill('Accessories',['Device / class','Interface','Driver','State'],(s.accessories??[]).map(x=>deviceRow(x,[x.label,x.kind,x.driver,null],kv(x.facts),classes[x.kind]??x.kind)),
  'Native USB and input enumeration; logical input classes not inferred');
 p.Accessories.groups=[...new Set(p.Accessories.rows.map(r=>r.group))];
 set('Accessories',{'Devices':p.Accessories.rows.length,'USB':p.Accessories.rows.filter(r=>r.group===classes.USB).length});
 fill('Storage',['Storage object','Type','Usage / state'],[...(s.mounts??[]).map(x=>row(x.id,[x.path,x.filesystem,bytes(x.capacity?.used)],kv({
  'Mount source':x.source,'Device':x.device,'Mount root':x.root,'Options':x.options,'Capacity':bytes(x.capacity?.total),'Used':bytes(x.capacity?.used),'Free':bytes(x.capacity?.free),'Available':bytes(x.capacity?.available)
 }))),...(s.hardware??[]).filter(x=>x.kind==='Block').map(x=>deviceRow(x,[x.label,'Block device',null],kv(x.facts)))], 'Mountinfo and block topology; capacity sampled for root only; select a block device for explicit health/firmware inspection');
 const root=s.mounts?.find(x=>x.path==='/')?.capacity;
 set('Storage',{'Capacity':bytes(root?.total),'Used':bytes(root?.used),'Available':bytes(root?.available)});
 fill('Network',['Interface','Wireless','Carrier','Link state','Receive','Transmit'],(s.network??[]).map(x=>deviceRow(x,[x.label,x.wireless?'Yes':'No',x.facts?.Carrier,x.facts?.State,null,null],kv(x.facts))),
  'Native interface counters; link status does not establish internet reachability');
 fill('Power',['Control','Current value','Availability'],(s.power??[]).map(x=>deviceRow(x,[x.label,x.facts?.['Temperature (m°C)']??x.facts?.['Charge (%)']??x.facts?.Status,null],kv(x.facts))),
  'Source-reported thermal and power readings. Select hwmon or CPU sources for fan, sensor and cumulative throttle inspection; no host power effects');
 if(platform){
  const batteryLabels={OS_VISIBLE:'Battery reported by OS',NONE_OBSERVED:'No OS-visible battery reported',UNKNOWN:'Battery inventory unknown'};
  p.Power.rows.unshift(row('host:battery-context',['Battery applicability',batteryLabels[platform.battery_observation]??batteryLabels.UNKNOWN,platform.battery_expectation??null],{
   'Reported chassis':platform.chassis_type??null,'Battery observation':batteryLabels[platform.battery_observation]??batteryLabels.UNKNOWN,
   'Chassis expectation':platform.battery_expectation??null,'Scope':'OS-visible inventory; chassis type is not proof of physical battery absence'
  }));
 }
 fill('Diagnostics',['Finding','Severity','Evidence'],[
 ...services.filter(x=>x.active==='failed').map(x=>row('failed:'+x.id,[x.name,'Failed service',x.sub],{Scope:x.scope})),
 ...proc.filter(x=>x.state==='Z').map(x=>row('zombie:'+x.id,[x.name,'Zombie process',String(x.pid)],{'Process identity':x.id}))
 ],'Reported states, not inferred causes');
 if(s.optional_deferred){
  p.Diagnostics.rows.unshift(row('observer:budget',['Optional collection deferred','Partial observation','Reader deadline reserve'],{'Source':'Native collection budget','Meaning':'Essential inventory remains available; supplemental startup/link/frequency readings may be absent'}));
  p.Automation.note+='; optional startup coverage may be deferred';
  p.Hardware.note+='; optional device readings may be deferred';
 }
 set('Diagnostics',{'Failed workers':s.service_coverage?.system&&s.service_coverage?.user?services.filter(x=>x.active==='failed').length:null,'Disk usage':bytes(root?.used),'Zombies':proc.filter(x=>x.state==='Z').length});
 const used=s.memory_kib?.MemTotal!=null&&s.memory_kib?.MemAvailable!=null?Math.max(0,s.memory_kib.MemTotal-s.memory_kib.MemAvailable):null;
 const swap=s.memory_kib?.SwapTotal!=null&&s.memory_kib?.SwapFree!=null?s.memory_kib.SwapTotal-s.memory_kib.SwapFree:null;
 v.overview=[metric('Overview','CPU',null,'Requires two native counter samples'),metric('Overview','Memory',kib(used),'Total minus MemAvailable'),
 metric('Overview','Storage',bytes(root?.used),'Root filesystem only'),metric('Overview','Swap',kib(swap),'Native swap counters'),
 metric('Overview','GPU',null,'Utilization unavailable; per-device frequency in Compute'),
 metric('Overview','Temperature',null,'See individual Power sensors')];
 const packageSensor=(s.power??[]).find(x=>x.facts?.Type==='x86_pkg_temp'&&/^-?[0-9]+$/.test(x.facts?.['Temperature (m°C)']??''));
 if(packageSensor)Object.assign(v.overview[5],cell(Number(packageSensor.facts['Temperature (m°C)'])/1000+' °C'),{note:'CPU package sensor: '+packageSensor.id});
 // Exact decimal counters for client-side rates, bounded to observed entities.
 v.nativeSample={boot:s.boot,clock:s.monotonic_ns,cpu:s.cpu,memory:s.memory_kib,disk:s.disk_sectors,
  processes:Object.fromEntries(proc.map(x=>[x.id,String(x.ticks)])),processClocks:Object.fromEntries(proc.map(x=>[x.id,x.sampled_ns??null])),
  network:Object.fromEntries((s.network??[]).filter(x=>x.sample).map(x=>[x.id,x.sample])),clockTicks:s.clock_ticks};
 return v;
}
