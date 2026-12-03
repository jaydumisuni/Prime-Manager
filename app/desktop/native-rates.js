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
// A native snapshot is a pull observation, not a replayable event stream.
function nativeClockTransition(now,previous,maxGap=35000000000n){
 const decimal=v=>typeof v==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(v)&&BigInt(v)<=18446744073709551615n;
 if(!decimal(now))return 'INVALID';
 if(previous==null)return 'INITIAL';
 if(!decimal(previous))return 'GAP';
 const elapsed=BigInt(now)-BigInt(previous);
 return elapsed<=0n?'STALE':elapsed>maxGap?'GAP':'CONTIGUOUS';
}
function nativeHistoryAppend(previous,value,gap=false,limit=120){
 const next=previous.slice(-limit);
 if(gap&&next.length&&next.at(-1)!==null)next.push(null);
 next.push(Number.isFinite(value)?value:null);
 return next.slice(-limit);
}
function nativeSelectionReport(source,receipt,props,historical=false){
 return JSON.stringify({schema:'manager.selection.report.v1',source:{host:source?.host?.id??null,
  generation:source?.host?.generation??null,transport:source?.transport?.kind??null},
  receipt:receipt??null,observation:historical?'HISTORICAL':'DISPLAYED_SOURCE_OBSERVATION',
  facts:Object.fromEntries(props)},null,2);
}
if(typeof module!=='undefined')module.exports={nativeRatePair,nativeClockTransition,nativeHistoryAppend,nativeSelectionReport};
