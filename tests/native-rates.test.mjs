import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const {nativeRatePair}=createRequire(import.meta.url)('../app/desktop/native-rates.js');
const a={identity:'device:1',clock:'1000000000',counters:['9007199254740993','5']};
const b={identity:'device:1',clock:'3000000000',counters:['9007199254741003','9']};
test('exact network and disk counter deltas',()=>{
 assert.deepEqual(nativeRatePair(b,a),['5','2']);
 assert.deepEqual(nativeRatePair(b,a,512n),['2560','1024']);
});
test('no cross-source, reset, missing or malformed rate',()=>{
 for(const bad of [null,{...b,identity:'new'},{...b,clock:a.clock},{...b,counters:['1','9']},{...b,counters:['bad','9']},{...b,counters:[null,'9']}])
  assert.equal(nativeRatePair(bad,a),null);
});
