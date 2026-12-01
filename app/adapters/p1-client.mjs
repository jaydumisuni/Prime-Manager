import {P1_ROUTES,P1_VERSION,selectP1Version,projectP1Reads} from './p1-read.mjs';
// Read-only P1 client. The caller supplies an existing read transport.
// Refresh requests coalesce. A closed client never publishes a late reply.
const MAX_RESPONSE=4*1024*1024;
const MAX_NODES=65536,MAX_DEPTH=32;
export function decodeP1Response(bytes,{maxBytes=MAX_RESPONSE,maxNodes=MAX_NODES}={}){
 if(!Number.isInteger(maxBytes)||maxBytes<1||maxBytes>12*1024*1024||
    !Number.isInteger(maxNodes)||maxNodes<1||maxNodes>300000)throw Error('INVALID_DECODE_LIMIT');
 if(!(bytes instanceof Uint8Array)||bytes.length>maxBytes)throw Error('RESPONSE_LIMIT');
 const raw=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
 let pos=0,nodes=0;
 const ws=()=>{while(pos<raw.length&&' \t\r\n'.includes(raw[pos]))pos++;};
 const invalid=()=>{throw Error('INVALID_JSON');};
 function string(){
  if(raw[pos]!=='"')invalid();
  const start=pos++;
  while(pos<raw.length){
   const ch=raw[pos++];
   if(ch==='\\'){if(pos>=raw.length)invalid();pos++;continue;}
   if(ch==='"'){
    const value=JSON.parse(raw.slice(start,pos));
    if(value.length>65536)throw Error('RESPONSE_STRING_LIMIT');
    return value;
   }
  }
  invalid();
 }
 const primitive=/(?:true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)/y;
 function scan(depth){
  ws();if(++nodes>maxNodes||depth>MAX_DEPTH)throw Error('RESPONSE_SHAPE_LIMIT');
  if(raw[pos]==='{'){
   pos++;ws();const keys=new Set();
   if(raw[pos]==='}'){pos++;return;}
   while(true){
    ws();const key=string();
    if(keys.has(key))throw Error('DUPLICATE_MEMBER');
    keys.add(key);if(keys.size>8192)throw Error('RESPONSE_SHAPE_LIMIT');
    ws();if(raw[pos++]!==':')invalid();scan(depth+1);ws();
    if(raw[pos]==='}'){pos++;return;}
    if(raw[pos++]!==',')invalid();
   }
  }
  if(raw[pos]==='['){
   pos++;ws();let count=0;
   if(raw[pos]===']'){pos++;return;}
   while(true){
    if(++count>8192)throw Error('RESPONSE_SHAPE_LIMIT');
    scan(depth+1);ws();
    if(raw[pos]===']'){pos++;return;}
    if(raw[pos++]!==',')invalid();
   }
  }
  if(raw[pos]==='"'){string();return;}
  primitive.lastIndex=pos;const m=primitive.exec(raw);if(!m)invalid();pos=primitive.lastIndex;
  if(/^-?[0-9]/.test(m[0])){
   const n=Number(m[0]);
   if(!Number.isFinite(n))throw Error('NONFINITE_NUMBER');
   // Integral values outside the exact JS range must use decimal strings.
   if(Number.isInteger(n)&&!Number.isSafeInteger(n))throw Error('INEXACT_INTEGER');
  }
 }
 scan(0);ws();if(pos!==raw.length)invalid();
 return JSON.parse(raw);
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
    const local=new AbortController();
    let timer;
    const onClose=()=>local.abort();
    controller.signal.addEventListener('abort',onClose,{once:true});
    const stopped=new Promise(resolve=>{
     local.signal.addEventListener('abort',()=>resolve(null),{once:true});
     timer=setTimeout(()=>local.abort(),this.#timeout);
    });
    let r;
    try{
     r=await Promise.race([this.#read({method:'GET',path:P1_ROUTES[name],headers:name==='versions'?{}:{'Prime-Interface-Accept':P1_VERSION},signal:local.signal}),stopped]);
    }finally{
     clearTimeout(timer);
     controller.signal.removeEventListener('abort',onClose);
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
