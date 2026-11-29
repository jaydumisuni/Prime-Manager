// Manager-local metric semantics. No native collector or Prime wire contract.
const U64=18446744073709551615n;
const decimal=v=>typeof v==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(v)&&BigInt(v)<=U64;
const signed=v=>typeof v==='string'&&/^-?[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)>=-9223372036854775808n&&BigInt(v)<=9223372036854775807n;
const text=v=>typeof v==='string'&&v.length>0&&v.length<=256;
const PROVENANCE=new Set(['CORE_OBSERVED','PROVIDER_OBSERVED','DERIVED','ESTIMATED','SHARED','UNATTRIBUTED','UNSUPPORTED','UNAVAILABLE']);
const UNITS=new Set(['BYTES','BYTES_PER_SECOND','MICROSECONDS','NANOSECONDS','COUNT','MILLI_CELSIUS','MILLIWATTS','MICROJOULES','RATIO']);
const fields=['host','boot','core','provider','incarnation','domain','subject','metric','unit','denominatorId','accountingRevision'];
const same=(a,b)=>fields.every(k=>a[k]===b[k])&&a.aggregation===b.aggregation&&a.partitionId===b.partitionId;
export function metric(input){
 if(!input||!fields.every(k=>text(input[k]))||!UNITS.has(input.unit)||!PROVENANCE.has(input.provenance)||
    !decimal(input.tick)||!text(input.clock)||!['GAUGE','COUNTER'].includes(input.kind))throw Error('INVALID_METRIC');
 const aggregation=input.aggregation??'NON_SUMMABLE',partitionId=input.partitionId??null;
 if(!['NON_SUMMABLE','DISJOINT_PARTITION'].includes(aggregation)||
    (aggregation==='DISJOINT_PARTITION'?(!text(partitionId)||['SHARED','UNATTRIBUTED','UNSUPPORTED','UNAVAILABLE'].includes(input.provenance)):partitionId!==null))
  throw Error('INVALID_ACCOUNTING_PARTITION');
 const absent=['UNSUPPORTED','UNAVAILABLE'].includes(input.provenance);
 if(absent?input.value!==null:!(decimal(input.value)||(input.unit==='MILLI_CELSIUS'&&input.kind==='GAUGE'&&signed(input.value))))throw Error('INVALID_VALUE');
 if(input.unit==='RATIO'){
   if(!(absent&&input.denominator===null)&&(!decimal(input.denominator)||input.denominator==='0'))throw Error('INVALID_DENOMINATOR');
 }else if(input.denominator!==null)throw Error('UNEXPECTED_DENOMINATOR');
 return {...Object.fromEntries(fields.map(k=>[k,input[k]])),tick:input.tick,clock:input.clock,kind:input.kind,
  provenance:input.provenance,value:input.value,denominator:input.denominator,aggregation,partitionId};
}
// Return exact decimal percentage for presentation only, preserving >100%
// when the declared denominator is one CPU and the numerator spans CPUs.
export function percent(input){
 const m=metric(input);if(m.unit!=='RATIO'||m.value===null)return null;
 const hundredths=(BigInt(m.value)*10000n+BigInt(m.denominator)/2n)/BigInt(m.denominator);
 return (hundredths/100n).toString()+'.'+(hundredths%100n).toString().padStart(2,'0');
}
export function counterDelta(previous,current){
 const a=metric(previous),b=metric(current);
 if(!same(a,b)||a.clock!==b.clock||a.kind!=='COUNTER'||b.kind!=='COUNTER'||
    a.provenance!==b.provenance||a.value===null||b.value===null||
    a.denominator!==b.denominator||BigInt(b.tick)<=BigInt(a.tick)||BigInt(b.value)<BigInt(a.value))return null;
 return {delta:(BigInt(b.value)-BigInt(a.value)).toString(),elapsedTicks:(BigInt(b.tick)-BigInt(a.tick)).toString()};
}
// Separate source series; gaps and discontinuities must not be interpolated.
// Capacity is a Manager presentation setting, not source history retention.
export class MetricHistory{
 #limit;#samples=[];
 constructor(limit=120){if(!Number.isInteger(limit)||limit<1||limit>4096)throw Error('INVALID_HISTORY_LIMIT');this.#limit=limit;}
 append(input,{gap=false}={}){
  const m=metric(input),prior=this.#samples.at(-1)?.sample;
  if(prior&&(gap||!same(prior,m)||prior.clock!==m.clock||prior.kind!==m.kind||
      prior.provenance!==m.provenance||prior.denominator!==m.denominator||BigInt(m.tick)<=BigInt(prior.tick)||
      prior.value===null||m.value===null||(m.kind==='COUNTER'&&BigInt(m.value)<BigInt(prior.value))))
   this.#samples.push({break:true,sample:m});
  else this.#samples.push({break:!prior,sample:m});
  if(this.#samples.length>this.#limit)this.#samples.shift();
 }
 view(){const v=structuredClone(this.#samples);if(v.length)v[0].break=true;return v;}
}
