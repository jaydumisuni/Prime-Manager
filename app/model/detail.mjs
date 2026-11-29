// Selection and detail are Manager presentation state, not a platform API.
// A detail reply must belong to the still-current selection and revision.
const fields=['host','lineage','generation','boot','core','provider','incarnation','domain'];
const same=(a,b)=>fields.every(k=>a?.[k]===b?.[k]);
const text=x=>typeof x==='string'&&x.length>0&&x.length<=512;
const sameTarget=(a,b)=>a?.kind===b?.kind&&a?.id===b?.id&&a?.domain===b?.domain&&a?.revision===b?.revision;
export class DetailSelection{
 #selected=null;#ticket=null;#detail=null;#sequence=0n;
 select(inventory,ref){
  const resolved=inventory.resolve(ref),v=inventory.metadata();
  this.#ticket=null;this.#detail=null;
  this.#selected={ref:structuredClone(ref),source:v.source};
  if(resolved.state!=='CURRENT')return {state:resolved.state,ticket:null};
  const target={kind:resolved.row.kind,id:resolved.row.id,domain:resolved.row.domain,revision:resolved.row.revision};
  this.#ticket={id:(++this.#sequence).toString(),source:v.source,target};
  return {state:'LOADING',ticket:structuredClone(this.#ticket)};
 }
 accept(inventory,reply){
  const t=this.#ticket;
  if(!t||!reply||reply.id!==t.id||!same(reply.source,t.source)||!sameTarget(reply.target,t.target))return false;
  const view=inventory.metadata(),resolved=inventory.resolve(t.target);
  if(!same(view.source,t.source)||resolved.state!=='CURRENT'||!sameTarget(resolved.row,t.target))return false;
  if(!['COMPLETE','PARTIAL','TRUNCATED','UNAVAILABLE'].includes(reply.coverage)||
     !Array.isArray(reply.fields)||reply.fields.length>128||(reply.coverage==='UNAVAILABLE'&&reply.fields.length!==0))return false;
  const names=new Set(),rows=[];
  for(const f of reply.fields){
   if(!f||!text(f.name)||names.has(f.name)||!(f.value===null||typeof f.value==='string'&&f.value.length<=4096))return false;
   names.add(f.name);rows.push({name:f.name,value:f.value});
  }
  this.#detail={coverage:reply.coverage,fields:rows};return true;
 }
 view(inventory){
  if(!this.#selected)return {state:'EMPTY',detail:null};
  const v=inventory.metadata();
  if(!same(v.source,this.#selected.source))return {state:'SOURCE_CHANGED',detail:null};
  const current=inventory.resolve(this.#selected.ref);
  if(current.state!=='CURRENT')return {state:current.state,detail:null};
  if(!this.#ticket||!sameTarget(current.row,this.#ticket.target))return {state:'REFRESH_REQUIRED',detail:null};
  return this.#detail?{state:'CURRENT',target:structuredClone(this.#ticket.target),source:structuredClone(this.#ticket.source),detail:structuredClone(this.#detail)}:{state:'LOADING',detail:null};
 }
 clear(){this.#selected=null;this.#ticket=null;this.#detail=null;}
}
