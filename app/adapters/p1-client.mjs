import {P1_ROUTES,P1_VERSION,selectP1Version,projectP1Reads} from './p1-read.mjs';
// Read-only P1 client. The caller supplies an existing read transport.
// Refresh requests coalesce. A closed client never publishes a late reply.
const MAX_RESPONSE=4*1024*1024;
const MAX_NODES=65536,MAX_DEPTH=32;
export function decodeP1Response(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length>MAX_RESPONSE)throw Error('RESPONSE_LIMIT');
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
 let count=0,stack=[[value,0]];
 while(stack.length){
  const [v,depth]=stack.pop();
  if(++count>MAX_NODES||depth>MAX_DEPTH)throw Error('RESPONSE_SHAPE_LIMIT');
  if(typeof v==='string'&&v.length>65536)throw Error('RESPONSE_STRING_LIMIT');
  if(v!==null&&typeof v==='object'){
   const values=Object.values(v);
   if(values.length>8192||count+stack.length+values.length>MAX_NODES)throw Error('RESPONSE_SHAPE_LIMIT');
   for(const x of values)stack.push([x,depth+1]);
  }
 }
 return value;
}
export class P1ReadClient{
 #read;#active=null;#view=null;#closed=false;#pending=null;#timeout;
 constructor(read,timeoutMs=3000){if(typeof read!=='function')throw Error('MISSING_READ_TRANSPORT');if(!Number.isInteger(timeoutMs)||timeoutMs<1||timeoutMs>60000)throw Error('INVALID_TIMEOUT');this.#read=read;this.#timeout=timeoutMs;}
 view(){return structuredClone(this.#view);}
 close(){this.#closed=true;this.#active?.abort();this.#active=null;this.#view=null;}
 refresh(){
  if(this.#closed)return Promise.resolve(null);
  if(this.#pending)return this.#pending;
  this.#pending=this.#refresh().finally(()=>{this.#pending=null;});
  return this.#pending;
 }
 async #refresh(){
  const controller=new AbortController();this.#active=controller;
  const current=()=>!controller.signal.aborted&&this.#active===controller&&!this.#closed;
  const read=async name=>{
   if(!current())return null;
   try{
    let timer;
    let onAbort;
    const stopped=new Promise(resolve=>{
     onAbort=()=>resolve(null);
     controller.signal.addEventListener('abort',onAbort,{once:true});
     timer=setTimeout(()=>{if(this.#active===controller&&!this.#closed)this.#view={state:'UNAVAILABLE',reason:'READ_TIMEOUT',data:null};controller.abort();},this.#timeout);
    });
    let r;
    try{
     r=await Promise.race([this.#read({method:'GET',path:P1_ROUTES[name],headers:name==='versions'?{}:{'Prime-Interface-Accept':P1_VERSION},signal:controller.signal}),stopped]);
    }finally{
     clearTimeout(timer);
     controller.signal.removeEventListener('abort',onAbort);
    }

    if(!current()||r?.status!==200)return null;
    return decodeP1Response(r.body);
   }catch{return null;}
  };
  const versions=await read('versions');
  if(!current())return null;
  const input={versions};
  if(selectP1Version(versions)){
   input.host=await read('host');
   // Sequential bounded reads: optional reads do not fan out or wake providers.
   for(const name of ['capabilities','hardware','storage','health']){
    if(!current())return null;
    input[name]=await read(name);
   }
  }
  if(!current())return null;
  this.#view=projectP1Reads(input);this.#active=null;
  return this.view();
 }
}
