# PM0 — Core dependency recovery (implementation frontier)

Source reviewed: Prime-OS main c209d2178c83203626f0f9eda89682d796bd321d; Manager roadmap 2b49936a82f8ad5ddbe30cb0e24f45b51957c312. This is a source inventory and dependency routing document, not a contract freeze. The local 459-ID review packet still requires reconciliation with published authority.

| UI surface | P1 source evidence | Required PM0 work / safe fallback |
|---|---|---|
| Overview | /v1/host, /v1/health, /v1/capabilities | Scoped admission, fresh observation envelopes; historical status never live |
| Workloads | PRIME_EXEC_V1, application projection | Recoverable workload registry, launch/initiator identity, lifecycle, containment and effective policy; unavailable until provided |
| Processes | No process inventory/control route in server.rs | Stable instance identity, authorized inventory, preflight and fenced mutation |
| Services | No service inventory/control route | Definitions, activation/restart/dependency graph, action evidence |
| Compute | Hardware graph, static CPU and memory inventory | CPU/memory/GPU/I/O/network accounting and denominator, domain, freshness; unsupported metrics unknown |
| Hardware | /v1/hardware | Scoped disclosure, graph revisions/events, hardware identity |
| Accessories | Hardware graph USB/input/sound/network arrays | Device class projection from mechanical evidence, stable devices, driver binding, permissions and action evidence; no fabricated devices |
| Storage | /v1/storage, root-only preflight | Observation freshness, pressure and per-workload accounting; preflight is not cleanup |
| Network | prime.system.status carrier and operstate | Internet reachability distinct from link state; scoped connection/throughput attribution, separate mutation authority |
| Automation | No scheduled worker inventory/control route | Activation policy and initiator, bounded lifecycle actions |
| Power | prime.system.status, /v1/system/power | Scope and purpose-bound authorization; system action evidence and disconnect semantics |
| Security | Unix peer credentials and P1 socket group/root checks | Mechanically bound principal/client, grant/disclosure mediation, protected effects |
| Diagnostics | /v1/health and capability limitations | Scoped events, pressure correlation, completeness |
| Logs & Audit | No Manager log/action journal route | Bounded disclosure, durable action journal, provenance/export policy |

Source details: crates/primed/src/server.rs checks root or dedicated socket group for Shell/power, and UID 0 for native launch and storage preflight. GET routes negotiate prime.capability.v1 1.0; these facts do not establish Manager admission. crates/prime-contracts/src/lib.rs defines host, capability, health and hardware projections but lacks the full PM0 observation envelope. PRIME_SYSTEM_STATUS_V1 limits network observations to link/carrier and excludes raw addresses/SSIDs; its read-only status is not mutation authority. Do not bind the UI directly to the socket.

First safe parallel construction: a renderer-only P1 fixture projection with explicit non-live/non-authorizing semantics; reconcile review packet; recover reusable Core contract dependencies in Prime-OS's own registered workspace. PM0 cannot exit until all 26 gates and owner freeze hold. PM1–PM5 remain the published dependency chain; PM5 remote integration must not introduce a Hosts tab into the approved local UI without owner review.
