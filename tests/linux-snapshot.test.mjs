import test from 'node:test';
import assert from 'node:assert/strict';
import {decodeNativeSnapshot} from '../app/providers/linux-snapshot.mjs';
const bytes=x=>new TextEncoder().encode(JSON.stringify(x));
const row={id:'process:b:2:1',pid:2,start:'1',ticks:'9007199254740993',rss:'1',virtual:'1',sampled_ns:'4',name:'worker'};
const valid={schema:'manager.native.linux.v1',boot:'b',hostname:'h',monotonic_ns:'5',clock_ticks:100,cpu:{},memory_kib:{},
 processes:[row],services:[],activation:[],hardware:[],accessories:[],network:[],power:[],mounts:[]};
test('native decoding retains exact counters and rejects changed identity',()=>{
 assert.equal(decodeNativeSnapshot(bytes(valid)).processes[0].ticks,row.ticks);
 assert.throws(()=>decodeNativeSnapshot(bytes({...valid,processes:[{...row,start:'2'}]})),/NATIVE_PROCESS_IDENTITY/);
 assert.throws(()=>decodeNativeSnapshot(bytes({...valid,processes:[row,row]})),/NATIVE_ROW_IDENTITY/);
 assert.throws(()=>decodeNativeSnapshot(bytes({...valid,processes:Array(4097).fill(row)})),/NATIVE_CARDINALITY/);
});
test('native parser rejects malformed UTF8, duplicate keys, excessive depth and payload',()=>{
 assert.throws(()=>decodeNativeSnapshot(new Uint8Array([255])));
 assert.throws(()=>decodeNativeSnapshot(new TextEncoder().encode('{"a":1,"a":2}')),/DUPLICATE_MEMBER/);
 assert.throws(()=>decodeNativeSnapshot(new TextEncoder().encode('['.repeat(33)+'0'+']'.repeat(33))),/RESPONSE_SHAPE_LIMIT/);
 assert.throws(()=>decodeNativeSnapshot(new Uint8Array(12*1024*1024+1)),/RESPONSE_LIMIT/);
});
