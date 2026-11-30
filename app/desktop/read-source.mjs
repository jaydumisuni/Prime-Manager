import {readFile} from 'node:fs/promises';
import {P1ReadClient,decodeP1Response} from '../adapters/p1-client.mjs';
import {createP1UnixReader} from '../adapters/p1-unix.mjs';
import {projectP1Details} from '../adapters/p1-details.mjs';
import {desktopProjection} from './view.mjs';
const matrix=JSON.parse(await readFile(new URL('../../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url),'utf8'));
const socket=process.argv[2]??process.env.PRIME_CORE_SOCKET??'/run/prime/core.sock';
const trace=[];
const read=createP1UnixReader(socket,x=>trace.push(x)),raw={};
const client=new P1ReadClient(async req=>{
 const reply=await read(req);
 if(reply.status===200&&['/v1/hardware','/v1/storage','/v1/capabilities'].includes(req.path))raw[req.path.slice(4)]=reply.body;
 return reply;
},1500);
try{
 const p1=await client.refresh();
 const details={};
 for(const [key,body] of Object.entries(raw))try{details[key]=decodeP1Response(body);}catch{}
 console.log(JSON.stringify(desktopProjection(matrix,p1,{kind:'P1_UNIX',socket,reads:trace},projectP1Details(p1,details))));
}finally{client.close();}
