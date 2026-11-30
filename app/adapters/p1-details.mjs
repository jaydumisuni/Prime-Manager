// PM2 read extensions from the *existing* P1 hardware/storage projections.
// No new upstream routes, collectors or control operations.
const text=v=>typeof v==='string'&&v.length>0&&v.length<=1024?v:null;
const exact=v=>Number.isSafeInteger(v)&&v>=0?String(v):null;
const flag=v=>typeof v==='boolean'?(v?'Yes':'No'):null;
const bytes=v=>exact(v)===null?null:exact(v)+' B';
const clean=o=>Object.fromEntries(Object.entries(o).filter(([,v])=>v!==null&&v!==undefined));
const scoped=(r,p1)=>r?.interface==='prime.capability.v1'&&r.interface_version===p1.version&&r.host_id===p1.host.id&&r.generation_id===p1.host.generation;
const rows=(data,key,mapper)=>{
 if(!Array.isArray(data)||data.length>4096)return [];
 const seen=new Set(),out=[];
 for(const v of data){
  const id=text(v?.[key]);if(id===null||seen.has(id))return [];
  seen.add(id);out.push(mapper(v,id));
 }
 return out;
};
const device=(id,title,identity,driver,detail)=>({id,title,identity,driver,detail:clean(detail)});
export function projectP1Details(p1,{hardware=null,storage=null,capabilities=null}={}){
 const result={hardware:[],accessories:{},mounts:{},storageSummary:{},firmware:{},usb:[],sourceLimits:[],generation:null};
 if(p1?.state!=='PROJECTED')return result;
 if(p1.capabilityState==='OBSERVED'&&scoped(capabilities,p1)&&Array.isArray(capabilities.capabilities)){
  const c=capabilities.capabilities.find(x=>x?.capability_id==='prime.generation.current');
  if(c?.capability_version==='1.0.0'&&c.provider?.generation_id===p1.host.generation&&c.placement?.host_id===p1.host.id&&
     ['AVAILABLE','DEGRADED'].includes(c.availability)&&['STAGED','BOOT_TRY','HEALTH_PROVING','KNOWN_GOOD','REJECTED','ROLLED_BACK','RECOVERY'].includes(c.resources?.state)){
   result.generation={state:c.resources.state,bootAttempts:exact(c.resources.boot_attempts_remaining)};
  }
 }
 const h=p1.hardware?.data,g=hardware?.graph;
 if(p1.hardware?.state==='OBSERVED'&&scoped(hardware,p1)&&g?.schema==='prime.hardware-graph.v1'&&
    exact(g.revision)===h.revision&&g.observed_at===h.observedAt){
  const i=g.inventory;
  const common={'Source revision':h.revision,'Observed at':h.observedAt};
  result.firmware=clean({'Firmware vendor':text(i.firmware?.bios_vendor),'Firmware version':text(i.firmware?.bios_version),
   'Firmware date':text(i.firmware?.bios_date),'UEFI':flag(i.firmware?.uefi),...common});
  result.hardware.push(...rows(i.pci_devices,'address',(v,id)=>device('pci:'+id,'PCI '+id,text(v.class_family)??text(v.class_code),text(v.driver),
    {'Bus':'PCI','Device identity':id,'Vendor ID':text(v.vendor_id),'Device ID':text(v.device_id),
     'Class':text(v.class_code),'Subsystem vendor':text(v.subsystem_vendor_id),'Subsystem device':text(v.subsystem_device_id),'Driver binding':text(v.driver),...common})));
  result.hardware.push(...rows(i.display_connectors,'kernel_name',(v,id)=>device('display:'+id,'Display '+id,text(v.status),null,
    {'Connector':id,'State':text(v.status),'Modes':Array.isArray(v.modes)&&v.modes.length<=128?v.modes.map(text).filter(Boolean).join(', '):null,...common})));
  const usb=rows(i.usb_devices,'kernel_name',(v,id)=>device('usb_devices:'+id,'USB '+id,text(v.product)??id,null,
    {'Connection path':id,'Manufacturer':text(v.manufacturer),'Vendor ID':text(v.vendor_id),'Product ID':text(v.product_id),
     'Device class':text(v.device_class),'Subclass':text(v.device_subclass),'Protocol':text(v.device_protocol),
     'Bus number':exact(v.bus_number),'Device number':exact(v.device_number),'Reported speed (Mb/s)':text(v.speed_mbps),...common}));
  result.usb=usb;
  for(const v of usb)result.accessories[v.id]=v.detail;
  result.hardware.push(...rows(i.block_devices,'kernel_name',(v,id)=>device('block:'+id,'Block '+id,text(v.model)??text(v.kind),null,
    {'Device kind':text(v.kind),'Size':bytes(v.size_bytes),'Read only':flag(v.read_only),'Removable':flag(v.removable),
     'Rotational':flag(v.rotational),'Logical block size':bytes(v.logical_block_size),'Physical block size':bytes(v.physical_block_size),
     'Vendor':text(v.vendor),...common})));
  for(const v of rows(i.block_devices,'kernel_name',(v,id)=>device('block_devices:'+id,id,null,null,
    {'Size':bytes(v.size_bytes),'Read only':flag(v.read_only),'Removable':flag(v.removable),'Rotational':flag(v.rotational),...common})))result.accessories[v.id]=v.detail;
  result.hardware.push(...rows(i.network_interfaces,'kernel_name',(v,id)=>device('network:'+id,'Network '+id,id,text(v.driver),
    {'Interface type':exact(v.interface_type),'Wireless':flag(v.wireless),'Driver binding':text(v.driver),...common})));
  for(const v of rows(i.network_interfaces,'kernel_name',(v,id)=>device('network_interfaces:'+id,id,null,null,
    {'Interface type':exact(v.interface_type),'Wireless':flag(v.wireless),'Driver binding':text(v.driver),...common})))result.accessories[v.id]=v.detail;
  result.hardware.push(...rows(i.sound_cards,'kernel_name',(v,id)=>device('sound:'+id,'Audio '+id,text(v.id),null,common)));
  result.hardware.push(...rows(i.input_devices,'kernel_name',(v,id)=>device('input:'+id,'Input '+id,text(v.name),null,common)));
  if(i.virtualization){
   const v=clean({'CPU VMX':flag(i.virtualization.cpu_vmx),'CPU SVM':flag(i.virtualization.cpu_svm),'KVM device present':flag(i.virtualization.kvm_device_present)});
   if(Object.keys(v).length)result.hardware.push(device('virtualization','Virtualization',null,null,{...v,...common}));
  }
  if(Array.isArray(g.limitations))result.sourceLimits=g.limitations.slice(0,64).map(text).filter(Boolean);
 }
 const s=p1.storage?.data,inv=storage?.inventory;
 if(p1.storage?.state==='OBSERVED'&&scoped(storage,p1)&&inv?.schema==='prime.storage-inventory.v1'&&inv.observed_at===s.observedAt){
  const current=new Map(s.mounts.map(m=>[m.id,m]));
  if(Array.isArray(inv.mounts)&&inv.mounts.length<=4096){
   for(const m of inv.mounts){
    const id=exact(m.mount_id),base=current.get(id);
    if(!base||base.filesystemKey!==m.filesystem_key||base.path!==m.mount_point)continue;
    result.mounts['mount:'+id]=clean({'Parent mount ID':exact(m.parent_mount_id),'Device major:minor':text(m.major_minor),
     'Mount root':text(m.root),'Mount source':text(m.mount_source),'Read only':flag(m.read_only),'Mount namespace':text(inv.mount_namespace_source),
     'Capacity source':text(m.capacity?.source),'Fragment size':bytes(m.capacity?.fragment_size_bytes),
     'Limitations':Array.isArray(m.limitations)?m.limitations.slice(0,64).map(text).filter(Boolean).join('; ')||null:null});
   }
  }
  const a=inv.generation_accounting;
  result.storageSummary=clean({'Root mount ID':exact(inv.root_mount_id),'Filesystem count':exact(inv.local_physical_totals?.filesystem_count),
   'Pressure':s.pressure,'Low threshold':bytes(inv.pressure?.low_threshold_bytes),'Critical threshold':bytes(inv.pressure?.critical_threshold_bytes),
   'Current generation usage':a?.current_generation_id===p1.host.generation?bytes(a.current_generation_bytes):null,
   'Previous known-good usage':a?.current_generation_id===p1.host.generation?bytes(a.previous_known_good_bytes):null,
   'Recovery usage':a?.current_generation_id===p1.host.generation?bytes(a.recovery_generation_bytes):null,
   'Staged generation usage':a?.current_generation_id===p1.host.generation?bytes(a.staged_generation_bytes):null,'Observed at':s.observedAt});
 }
 return result;
}
