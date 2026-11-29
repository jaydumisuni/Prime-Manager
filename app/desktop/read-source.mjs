import {readFile} from 'node:fs/promises';
import {P1ReadClient} from '../adapters/p1-client.mjs';
import {createP1UnixReader} from '../adapters/p1-unix.mjs';
import {desktopProjection} from './view.mjs';
const matrix=JSON.parse(await readFile(new URL('../../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url),'utf8'));
const socket=process.argv[2]??process.env.PRIME_CORE_SOCKET??'/run/prime/core.sock';
const trace=[];
const client=new P1ReadClient(createP1UnixReader(socket,x=>trace.push(x)),1500);
try{
 const p1=await client.refresh();
 console.log(JSON.stringify(desktopProjection(matrix,p1,{kind:'P1_UNIX',socket,reads:trace})));
}finally{client.close();}
