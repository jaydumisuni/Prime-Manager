// Native P1 read transport. The path is selected by the operator/environment,
// following the existing Prime Core client convention; no fallback collector.
import http from 'node:http';
import {P1_ROUTES} from './p1-read.mjs';
const paths=new Set(Object.values(P1_ROUTES));
const MAX=4*1024*1024;
export function createP1UnixReader(socketPath,trace=()=>{}){
 if(typeof socketPath!=='string'||!socketPath.startsWith('/')||socketPath.includes('\0'))throw Error('INVALID_SOCKET_PATH');
 return ({method,path,headers,signal})=>new Promise((resolve,reject)=>{
  if(method!=='GET'||!paths.has(path)){reject(Error('UNSUPPORTED_READ'));return;}
  let settled=false;
  const finish=(error,result)=>{
   if(settled)return;settled=true;
   trace({path,status:result?.status??null,error:error?.code??error?.message??null});
   error?reject(error):resolve(result);
  };
  const req=http.request({socketPath,path,method:'GET',headers:{...headers,Connection:'close'},agent:false,signal},res=>{
   const chunks=[];let size=0;
   res.on('data',chunk=>{
    if(settled)return;
    size+=chunk.length;
    if(size>MAX){const e=Error('RESPONSE_LIMIT');finish(e);req.destroy(e);return;}
    chunks.push(chunk);
   });
   res.on('error',e=>finish(e));
   res.on('aborted',()=>finish(Error('RESPONSE_ABORTED')));
   res.on('end',()=>finish(null,{status:res.statusCode,body:Buffer.concat(chunks)}));
  });
  req.on('error',e=>finish(e));req.end();
 });
}
