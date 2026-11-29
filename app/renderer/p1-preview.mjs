// Presentation-only adapter for sanitized P1 fixtures. Never opens Core IPC,
// accepts grants, declares live observations, or enables actions.
const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const AVAILABILITY = new Set(['AVAILABLE','DEGRADED','UNAVAILABLE','INCOMPATIBLE']);
const HEALTH = new Set(['HEALTHY','DEGRADED','FAILED','UNKNOWN']);
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const text = x => typeof x === 'string' && x.length > 0 && x.length <= 256;
const version = x => object(x) && x.interface === 'prime.capability.v1' && x.interface_version === '1.0';
const unavailable = reason => ({mode:'FIXTURE', state:'UNAVAILABLE', reason, live:false, actions:[], capabilities:[]});

export function projectP1Fixture(host, caps) {
  if (!version(host) || !version(caps)) return unavailable('INCOMPATIBLE_INTERFACE');
  const h = host.host;
  if (!object(h) || !ID.test(typeof h.host_id === 'string' ? h.host_id : '') ||
      !text(h.host_arch) || !text(h.generation_id))
    return unavailable('INVALID_HOST');
  if (caps.host_id !== h.host_id || caps.generation_id !== h.generation_id)
    return unavailable('HOST_OR_GENERATION_MISMATCH');
  if (!Array.isArray(caps.capabilities) || caps.capabilities.length > 1024)
    return unavailable('INVALID_CAPABILITY_LIST');
  const seen = new Set(), rows = [];
  for (const c of caps.capabilities) {
    if (!object(c) || !text(c.capability_id) || !text(c.capability_version) ||
        !AVAILABILITY.has(c.availability) || seen.has(c.capability_id) ||
        !object(c.health) || !HEALTH.has(c.health.status))
      return unavailable('INVALID_CAPABILITY_DESCRIPTOR');
    seen.add(c.capability_id);
    // Do not pass through arbitrary resources, permissions, tokens or logs.
    rows.push({id:c.capability_id, version:c.capability_version,
      reportedAvailability:c.availability, reportedHealth:c.health.status,
      actionAvailable:false});
  }
  return {mode:'FIXTURE', state:'PREVIEW', live:false, actions:[],
    host:{id:h.host_id, architecture:h.host_arch, generation:h.generation_id},
    capabilities:rows};
}
