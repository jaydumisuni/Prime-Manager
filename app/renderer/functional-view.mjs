// PM0 presentation binding: consumes the approved functional field inventory,
// not the historical demo data. No source calls or effect dispatch.
const INVENTORY_PAGE={Overview:'workload',Workloads:'workload',Processes:'process',Services:'service'};
const unknown=()=>({state:'UNAVAILABLE',value:null});
const val=(root,path)=>{
 if(!root||typeof path!=='string'||path.includes('[]'))return null;
 return path.split('.').reduce((v,k)=>v&&Object.hasOwn(v,k)?v[k]:null,root);
};
const ref=r=>({kind:r.kind,id:r.id,domain:r.domain});
const sameSource=(a,b)=>['host','lineage','generation','boot','core','provider','incarnation','domain'].every(k=>a?.[k]===b?.[k]);
const match=(a,b)=>a?.kind===b?.kind&&a?.id===b?.id&&a?.domain===b?.domain;
function rowValue(r,label){
 switch(label){
  case 'Workload / process':case 'Workload hierarchy':case 'Workload':case 'Process':case 'Service':return r.label;
  case 'PID':return r.pid;
  case 'Owner':case 'Ownership':return r.owner;
  case 'State':return r.state;
  case 'Scope':return r.serviceScope;
  case 'Activation':return r.activationLabel;
  case 'Definition':return r.definitionRevision;
  case 'Restart policy':return r.restartPolicy;
  case 'Last exit':return r.lastExit;
  case 'Execution path':return r.path;
  case 'Engine':case 'Runtime':return r.runtime??r.path.findLast(x=>x.kind==='RUNTIME')?.id??null;
  case 'Classification':case 'Type':return r.classification;
  default:return null;
 }
}
export function presentPage(matrix,page,{inventory=null,p1=null,selected=null,query='',detail=null}={}){
 const fields=matrix.features.filter(r=>r.surface===page);
 if(!fields.length)throw Error('UNKNOWN_FUNCTIONAL_PAGE');
 const columns=fields.filter(f=>f.kind==='column').map(f=>f.label);
 const actions=fields.filter(f=>f.kind==='action').map(f=>({label:f.label,operation:f.operation,enabled:false,reason:'SOURCE_ACTION_NOT_CONNECTED'}));
 const iv=inventory?.view(),kind=INVENTORY_PAGE[page];
 const p1Matches=!iv||p1?.host?.id===iv.source.host&&p1?.host?.generation===iv.source.generation;
 const rows=kind&&iv?iv.rows.filter(r=>r.kind===kind&&r.label.toLocaleLowerCase().includes(String(query).toLocaleLowerCase())):[];
 const selectedRow=iv?.rows.find(r=>match(r,selected)&&r.kind===kind);
 const rowState=iv?.state==='CURRENT'?'FIXTURE':'STALE';
 function field(f,r){
  if(r){
   const value=rowValue(r,f.label);
   if(value!==null&&value!==undefined)return {state:rowState,value:structuredClone(value)};
  }
  if(f.source_binding?.status==='P1_PROJECTION_ONLY'&&p1Matches&&p1?.state==='PROJECTED'){
   if(f.source_binding.model_field.includes('[]'))return unknown(); // row-specific binding needs a selected source object
   const value=val(p1,f.source_binding.model_field);
   return value===null||value===undefined?unknown():{state:'FIXTURE',value:structuredClone(value)};
  }
  return unknown();
 }
 return {page,mode:'FIXTURE',live:false,inventoryState:iv?.state??'UNAVAILABLE',coverage:iv?.coverage??'UNKNOWN',
  columns,rows:rows.map(r=>({ref:ref(r),cells:fields.filter(f=>f.kind==='column').map(f=>field(f,r))})),
  metrics:fields.filter(f=>f.kind==='metric').map(f=>({label:f.label,...field(f,selectedRow)})),
  inspector:fields.filter(f=>f.kind==='inspector').map(f=>{
   const v=detail?.state==='CURRENT'&&iv?.state==='CURRENT'&&selectedRow&&sameSource(detail.source,iv.source)&&match(detail.target,selectedRow)&&detail.target.revision===selectedRow.revision?detail.detail?.fields?.find(x=>x.name===f.label):null;
   return {label:f.label,...(v?{state:v.value===null?'UNAVAILABLE':'FIXTURE',value:v.value}:field(f,selectedRow))};
  }),actions};
}
