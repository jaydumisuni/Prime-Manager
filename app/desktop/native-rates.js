// Exact counters and local monotonic clocks. No inferred aggregate or
// rate across a missing sample, source replacement, or counter reset.
function nativeRatePair(now, before, factor=1n){
 if(!now||!before||!now.identity||now.identity!==before.identity)return null;
 const valid=v=>typeof v==='string'&&/^(0|[1-9][0-9]{0,39})$/.test(v);
 if(![now.clock,before.clock,...(now.counters??[]),...(before.counters??[])].every(valid)||
    now.counters?.length!==2||before.counters?.length!==2)return null;
 const elapsed=BigInt(now.clock)-BigInt(before.clock);
 if(elapsed<=0n)return null;
 const result=now.counters.map((v,i)=>BigInt(v)-BigInt(before.counters[i]));
 if(result.some(v=>v<0n))return null;
 return result.map(v=>(v*factor*1000000000n/elapsed).toString());
}
if(typeof module!=='undefined')module.exports={nativeRatePair};
