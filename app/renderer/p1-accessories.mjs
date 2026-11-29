// Fixture-only projection of the published P1 hardware graph. The P1 input
// schema has names, not trusted logical input classes; never infer keyboard,
// mouse, or HID membership from product strings. No control authority.
const CLASSES = [
  'Audio inputs and outputs','Bluetooth','Cameras','Disk drives','Display adapters',
  'Human Interface Devices','Keyboards','Mice and other pointing devices','Monitors',
  'Network adapters','Other devices','Portable Devices','Ports (COM & LPT)',
  'Printers','Sound, video and game controllers','System devices',
  'Universal Serial Bus controllers','Universal Serial Bus devices','Virtual devices'
];
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const safe = x => typeof x === 'string' && x.length > 0 && x.length <= 256 ? x : null;
const missing = reason => ({mode:'FIXTURE',live:false,state:'UNAVAILABLE',reason,classes:[],actions:[]});
export function projectP1Accessories(host, hardware) {
  if (!object(host) || host.interface !== 'prime.capability.v1' || host.interface_version !== '1.0' ||
      !object(hardware) || hardware.interface !== host.interface || hardware.interface_version !== host.interface_version)
    return missing('INCOMPATIBLE_INTERFACE');
  const h = host.host, graph = hardware.graph;
  if (!object(h) || !safe(h.host_id) || !safe(h.generation_id) ||
      hardware.host_id !== h.host_id || hardware.generation_id !== h.generation_id)
    return missing('HOST_OR_GENERATION_MISMATCH');
  if (!object(graph) || graph.schema !== 'prime.hardware-graph.v1' || !object(graph.inventory))
    return missing('INVALID_HARDWARE_GRAPH');
  const groups = new Map(CLASSES.map(name => [name, []]));
  const seen = new Set();
  function add(group, source, item, label, driver = null) {
    if (!object(item) || !safe(item.kernel_name)) throw new Error('INVALID_DEVICE');
    const key = source + ':' + item.kernel_name;
    if (seen.has(key)) throw new Error('DUPLICATE_DEVICE');
    seen.add(key);
    groups.get(group).push({fixtureKey:key,label:safe(label)||item.kernel_name,driver:safe(driver),
      classificationEvidence:source,stableTarget:false,actionAvailable:false});
  }
  const sources = [
    ['usb_devices','Universal Serial Bus devices', x=>x.product, ()=>null],
    ['input_devices','Other devices', x=>x.name, ()=>null],
    ['network_interfaces','Network adapters', x=>x.kernel_name, x=>x.driver],
    ['sound_cards','Sound, video and game controllers', x=>x.id, ()=>null],
    ['block_devices','Disk drives', x=>x.model, ()=>null]
  ];
  const missingSources = [];
  try {
    for (const [source,group,label,driver] of sources) {
      const rows = graph.inventory[source];
      if (rows === undefined) { missingSources.push(source); continue; }
      if (!Array.isArray(rows) || rows.length > 4096) return missing('INVALID_INVENTORY');
      for (const row of rows) {
        if (!object(row)) return missing('INVALID_DEVICE');
        // Only explicitly removable block devices belong in Accessories.
        if (source === 'block_devices' && row.removable !== true) continue;
        add(group,source,row,label(row),driver(row));
      }
    }
  } catch (err) { return missing(err.message); }
  return {mode:'FIXTURE',live:false,state:'PREVIEW',completeness:'PARTIAL',
    limitations:['P1 does not provide trusted logical input classes or stable action targets.', ...missingSources.map(x=>'Absent source: '+x)],
    actions:[],classes:[...groups].map(([name,devices])=>({name,devices,enumeration:'PARTIAL'}))};
}
