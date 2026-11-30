# PM0 — Prime adapter dependency recovery (historical integration inventory)

**Scope correction:** This inventory describes the Prime adapter only. It is not a standalone Manager backlog or an implementation blocker. Native Linux observations and typed controls belong to Manager under the current ROADMAP.md. The old PM0 proof remains historical; the standalone native-provider contract amendment is tracked in PM0_EXIT_LEDGER.json.

Source reviewed: Prime-OS main c209d2178c83203626f0f9eda89682d796bd321d; Manager functional roadmap ddcbcee3e63b5e8d76e082334c755769dcd16c0c. This is a source inventory and dependency routing document, not a contract freeze. The historical 459-ID review packet is reference material only; do not use it as governing requirements.

| UI surface | P1 source evidence | Required PM0 work / safe fallback |
|---|---|---|
| Overview | /v1/host, /v1/health, /v1/capabilities | Fresh observation; historical status never live |
| Workloads | PRIME_EXEC_V1, application projection | Recoverable workload registry, launch/initiator identity, lifecycle, containment and effective policy; unavailable until provided |
| Processes | No process inventory/control route in server.rs | Stable instance identity, process inventory and operation results |
| Services | No service inventory/control route | Definitions, activation/restart/dependency graph, action evidence |
| Compute | Hardware graph, static CPU and memory inventory | CPU/memory/GPU/I/O/network accounting and denominator, domain, freshness; unsupported metrics unknown |
| Hardware | /v1/hardware | Graph revisions/events, hardware identity |
| Accessories | Hardware graph USB/input/sound/network arrays | Device class projection from mechanical evidence, stable devices, driver binding and action results; no fabricated devices |
| Storage | /v1/storage, root-only preflight | Observation freshness, pressure and per-workload accounting; preflight is not cleanup |
| Network | prime.system.status carrier and operstate | Internet reachability distinct from link state; scoped connection/throughput attribution, separate mutation authority |
| Automation | No scheduled worker inventory/control route | Activation policy and initiator, bounded lifecycle actions |
| Power | prime.system.status, /v1/system/power | System action results and disconnect semantics |
| Diagnostics | /v1/health and capability limitations | Scoped events, pressure correlation, completeness |
| Logs & Audit | No Manager log/action journal route | Bounded logs, operation history, source provenance |

Source details: crates/primed/src/server.rs checks root or dedicated socket group for Shell/power, and UID 0 for native launch and storage preflight. GET routes negotiate prime.capability.v1 1.0; these facts do not establish Manager admission. crates/prime-contracts/src/lib.rs defines host, capability, health and hardware projections but lacks the full PM0 observation envelope. PRIME_SYSTEM_STATUS_V1 limits network observations to link/carrier and excludes raw addresses/SSIDs; its read-only status is not mutation authority. Do not bind the UI directly to the socket.

First safe parallel construction: a renderer-only P1 fixture projection with explicit non-live/non-authorizing semantics; record upstream dependency requirements without modifying Prime OS. The original 20-gate PM0 freeze remains historical evidence; the native-provider delta in gates 2 and 23 is separately qualified. Historical security requirements are not part of that gate. PM1–PM5 remain the published dependency chain; PM5 remote integration must not introduce a Hosts tab into the approved local UI without owner review.

## Owner scope correction and withdrawal — 2026-11-29

Prime Manager is the sole implementation scope of this work. The owner has a separate security design to be developed at its designated stage. Do not invent or implement that design, its authentication, authorization, key or trust-anchor infrastructure, sandbox, protected disclosure scheme, journal security, or release security in Manager or Prime OS. The current functional roadmap supersedes the removed clauses. For Prime-owned capabilities, Manager consumes the eventual owner-approved interfaces. Standalone Manager independently uses supported native OS facilities. The Security page remains only in the historical approved visual reference, not the active implementation.

The out-of-scope Core proposal was withdrawn. It must not be restored or treated as a source of design authority. Prime OS main is unchanged.

Retain approved HTML, device-class presentation, non-live P1 fixtures, feature ownership inventory and the functional roadmap requirements. Complete Manager-specific work; record absent platform capability as unavailable. Cookpit and Tenfold continue only the Manager-local proof jobs. No other supervisor allocations or schedules are changed.
