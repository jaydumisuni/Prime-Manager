# Prime Manager — Roadmap

**Repository:** `jaydumisuni/Prime-Manager`
**Product:** Prime Manager
**Authority:** THETECHGUY DIGITAL SOLUTIONS / Prime Manager product architecture
**Scope authority:** current canonical roadmap
**Status:** **MANAGER FUNCTIONAL ROADMAP**
**Review state:** PM0 historical functional baseline frozen; standalone native-provider amendment pending proof; PM1 is the current implementation phase

---

# Product scope

Prime Manager is a complete, independently installable task and system management application. Prime OS is a delivery target, not the product's runtime dependency. It must run on supported ordinary PCs without Prime OS or Prime Core. Ubuntu/Linux is the first standalone implementation and qualification host (KRATOS); other operating systems, including Windows, gain native backends and their own compatibility/proof matrix. No claim of universal support is made without a backend and evidence.

One shared application, UI, normalized functional models, operation lifecycle and provider interface serve all platforms. Manager owns its standalone native backend implementations, including live workload/process/service inventory, telemetry, deep inspection and typed system controls. In standalone mode, the selected backend uses documented host OS interfaces and respects their existing limits; it may directly consume native process, device, service, resource and hardware interfaces. In Prime mode, the Prime adapter consumes Prime Core and its Providers for capabilities they own. Do not duplicate or modify Prime OS infrastructure from this project. Missing Prime-specific capabilities do not block standalone development or release.

Security architecture, design, implementation and qualification belong to the owner's separate project scope. They are not Manager features, milestones, prerequisites or workforce assignments. Do not modify Prime OS from Manager work. Operational correctness (stable target identity, accurate measurements, bounded resource usage, explicit confirmation, reliable outcomes and recovery) remains part of Manager.

The 13 functional pages in the approved visual reference define initial navigation. Section numbers retain their original identifiers. PM0's prior contract freeze is historical evidence, not proof of the new native adapters. Qualify the standalone backend contract amendment before accepting its new effects.

---

# 1. Purpose

Deliver a professional standalone task and system manager that can inspect and control supported host workloads, processes, services, startup activity, resources, hardware, peripherals, storage, network, power and diagnostics. Show actual source ownership, lifecycle, execution domain, measurements, effective limits, operation results and uncertainty. Prime-specific generation, component, Profile/Policy and recovery details are an integration surface, not a dependency for the normal PC experience. The same complete application is later delivered as a Prime OS feature through the Prime adapter.

---

# 2. Permanent product rules

## 2.1 Workload-first, process-deep

> **Prime Manager is workload-first and process-deep.**

A logical workload is the preferred managed unit where the selected backend supplies reliable identity and membership. Processes remain available for low-level inspection. A native service, application or execution group is not relabeled as a Prime workload.

## 2.2 Selected backend owns reported observations and effects

> **Standalone Manager uses documented native OS interfaces through its own backend. Prime mode uses Prime Core and its Providers for Prime-owned capabilities. The common UI and models never fabricate machine facts or execute arbitrary commands.**

## 2.3 Unknown remains unknown

> **When the selected backend does not know, Manager reports UNKNOWN.**

No fake zeroes, ownership, compatibility, completion, ordering, precision or resource attribution.

## 2.4 Support broadly, activate narrowly

Opening Manager must not unnecessarily:

- wake a discrete GPU;
- spin sleeping media;
- launch a VM;
- activate a dormant runtime;
- start a remote Provider;
- unlock encrypted foreign storage;
- bring up a disabled interface;
- enable expensive tracing;
- retain high-cost telemetry after the relevant surface closes.

## 2.5 Distress usefulness

Manager should remain useful under CPU, memory and I/O pressure while the minimum native OS, input/compositor and application runtime remains operational.

This does not make Manager:

- a replacement for Prime Recovery;
- more important than the OS, its recovery tools, compositor or essential input;
- guaranteed to cold-start if the OS or application runtime itself is unavailable.

Terminal and Recovery remain fallback operator paths.

## 2.6 Observation is not mutation

Opening a view or running preflight must not silently perform the requested target mutation. Any observation that activates hardware/providers or materially perturbs the target must declare that effect.

---

# 3. Permanent authority boundary

## Standalone host mode

Manager owns the native provider, its normalized observation and action interfaces, native source mappings and bounded action/result tracking. The OS kernel, native service manager and device/resource interfaces remain the underlying machine authorities. The Linux provider may use /proc, /sys, cgroup v2, systemd D-Bus and documented system calls for actual observation and supported typed control. Other host providers use their documented native equivalents. Use stable host/boot/process identities, current-target readback, explicit unsupported states and truthful results; do not invent capabilities or arbitrary-command surfaces.

## Prime mode

Prime OS retains authority over its own generation, Core, workload policy, component, capability/Provider, recovery and managed operation semantics. Manager consumes the appropriate Prime interfaces and does not replace their authority. A missing Prime-owned capability is unavailable in that adapter; it does not prevent the standalone provider from implementing the corresponding general host function.

## Shared Manager

Manager owns the common application, backend selection, navigation, tables, graphs, resource/accounting models, typed operation UX and orchestration, bounded session history, and reports. Source provenance is explicit, and native and Prime sources must not silently overlap or double-count. Do not create competing OS-wide authorities, duplicate Prime Core or implement unrelated OS subsystems.

---

# 4. Ecosystem boundaries

## AgentOps

AgentOps owns semantic Operation lifecycle. Manager native backends perform typed host actions; the Prime adapter consumes Prime-owned actions. A host action may correlate with an AgentOps Operation without competing with its lifecycle model.

## Ptah

Ptah owns higher-level Workspace, Activity, Attempt, Environment, Node, Provider and Evidence semantics. Prime may later expose stricter constraints imposed by Ptah but does not duplicate Ptah concepts.

## Origins

Origins may aggregate Prime Hosts into Nodes/missions. Origins discovery is not a machine-control capability.

## Hunter

Hunter may explain Manager evidence. Manager correctness does not depend on Hunter.

## Oracle

Oracle remains an optional AI eyes-and-hands/workstation-control layer. It is not PM5's canonical human fleet-management transport.

## Grid-Knight

Grid-Knight is a separate project; Manager does not duplicate its functions.

## Prime Terminal

Terminal owns PTY sessions, command parsing and interactive shell/runtime behavior. Manager and Terminal consume the same relevant Prime process/service/resource capabilities. Manager does not become a generic launcher or terminal.

## Prime Shell / Settings

Shell and Settings own everyday quick controls/configuration. Manager owns deep operator inspection and bounded advanced control.

## Prime Recovery

Recovery remains independently usable when normal Prime application/Core operation is unavailable. Manager is not the offline recovery environment.

---

# 5. Standalone release and Prime OS integration

Standalone Manager is built, installed, launched and qualified independently on supported PCs using the existing Builder. Ubuntu/Linux on KRATOS is the first live acceptance target. Windows and other supported hosts receive separate native adapter qualification and platform packaging; a missing additional OS adapter does not invalidate a proven Linux milestone. Preserve Prime OS P1. Prime integration is a delivery of the same complete application using the Prime adapter in a supported generation, not a prerequisite or duplicate application. Manager PM numbers do not correspond to Prime OS phase numbers.

---

# 6. Manager-owned native backend and platform dependencies

Implement a typed backend contract shared by the native Linux provider, future native providers and the existing Prime adapter. The Manager-owned Linux provider supplies live process/workload identity, supervision and lifecycle, service definitions and activations, resource/telemetry sampling, hardware/device and mount/network/power facts, deep inspection, supported native controls and observed results. Use host-native facilities rather than waiting for Prime Core. Record each capability as available, partial, unsupported or unavailable per backend and host. Real unsupported optional hardware/OS capabilities may degrade independently; required native baseline operations must work to close PM1/PM2. Prime-only capabilities remain in the Prime adapter. No production Prime Core boot is needed to develop or qualify the Linux standalone application.

---

# 7. Product shape

Initial primary navigation: Overview, Workloads, Processes, Services, Compute, Hardware, Accessories, Storage, Network, Automation, Power, Diagnostics, Logs & Audit.

Hardware covers internal system components. Accessories groups attached devices by their native device classes, including separate HID, keyboard and pointing-device groups. Workloads explain what runs and why; Processes expose the implementing processes; Services expose definitions, activations and persistence. Hosts/fleet is later PM5 scope, not a duplicate local navigation surface.

---

# PM0 — Authority & Contracts

## Goal

Freeze Manager-facing functional semantics, source ownership, presentation and conformance before implementation. Manager owns its native backend contracts and implementation; Prime-owned platform contracts remain with Prime. The prior PM0 freeze remains historical evidence, while the native-provider contract amendment requires qualification.

---

# 8. PM0 reusable capability families

Define reusable normalized inventory, workload/process/service lifecycle and operations, resource control, telemetry, device/storage/network/power observations, source events and logs, operation results, history and transition-blocker reporting. Native OS authorities and Prime capabilities are distinct source implementations. The existing PM0 normalized models are reused; their native source mappings and newly introduced operations must be reviewed and proven under the contract amendment protocol.

---

# 9. Required vs optional capability dependencies

Manager requires enough available capability information to identify the Host, negotiate compatibility and display degraded state. Advanced telemetry, storage depth, GPU, diagnostics and optional Providers degrade only affected surfaces when unavailable.

---

# 10. Manager application architecture

Separate the common UI, typed model/operation layer and host providers. One native Linux backend implements actual observation and supported controls through the OS; other supported OS backends implement the same normalized interfaces. The existing Prime adapter consumes the Prime capability interface. Backend selection is explicit, source identities and supported capabilities are negotiated or discovered, and unknown facts remain unknown. No arbitrary-command execution UI or Prime OS dependency in standalone mode. Builder packages the complete application.

---

# 11. Manager instance semantics

PM0 explicitly decides whether one Manager client instance per login/session is enforced or multiple simultaneous instances are supported.

If multiple are supported, each has a distinct client-instance identity. Subscriptions, preflights and action identity are instance-bound.

---

# 12. Common observation envelope

Dynamic projections should carry enough metadata to establish:

- Host ID and lineage context;
- generation;
- boot epoch;
- Core epoch;
- Provider/source identity and epoch where relevant;
- observation timestamp;
- source monotonic sequence/time where relevant;
- local receipt time for remote/provider data;
- opaque revision/precondition token;
- completeness;
- observation scope;
- limitations.

Different capability families may have independent consistency/revision domains. Manager must not imply that the entire machine was observed atomically unless the selected source explicitly guarantees it.

---

# 13. Stable identity model

Freeze semantics for:

- Host;
- generation;
- boot;
- Core;
- Provider instance;
- application;
- Application Profile revision;
- Workload Policy revision;
- workload instance;
- workload launch;
- process instance;
- thread instance later;
- service definition;
- service activation instance;
- device/interface/storage/sensor/driver binding;
- Host action;
- client instance.

---

# 14. Host migration / rebind / clone safety

Moving Prime storage to materially different hardware normally yields a new Host identity.

Manager persistence is split into:

- **global user preferences** — layout, columns and similar UI choices;
- **Host-scoped cache/history** — keyed to exact Host/lineage identity;
- **Host action/audit truth** — never Manager-owned.

Old Host snapshots/actions may remain historical lineage evidence but never become current state on a newly identified Host.

If cloned storage produces ambiguous/forked Host identity, fleet mutation remains unavailable until the responsible host identity source resolves it.

---

# 15. Source authority and backend epochs

A Manager instance consumes one selected source for each host/boot/execution domain and tracks native provider or Prime Core epochs. A native provider may be local/in-process; it is not a second OS kernel or a mandatory daemon. Rebinding or source replacement invalidates stale identities, requests and histories. Prime Core epochs apply only to the Prime adapter.

---

# 16. Execution path and placement

Do not permanently model execution as one flat enum.

Reserve a revisioned execution path, for example:

```text
Prime Host → Provider → VM → guest runtime → guest process
```

or:

```text
Prime Host → VM → container → process
```

Each layer may expose identity, Provider, resources, observation depth, mutation depth, fence and clock domain.

Placement may change during workload lifetime. Actions whose safety depends on placement bind the observed placement revision.

---

# 17. Workload lifecycle and continuity

Use a portable workload lifecycle class such as:

- ADMITTED;
- STARTING;
- RUNNING;
- SUSPENDED;
- STOPPING;
- COMPLETED;
- FAILED;
- INTERRUPTED;
- LOST_OR_UNKNOWN.

Providers may expose richer native detail.

Each backend declares whether a workload instance can survive backend restart, Host reboot or Provider reconnect. Continuity must be mechanically proven. Otherwise the responsible backend creates a new workload instance identity or reports the prior state interrupted/unknown.

Completion should carry a portable class such as SUCCEEDED, FAILED, TERMINATED, CRASHED, INTERRUPTED or UNKNOWN plus optional domain-native status.

---

# 18. Live workload registry

Historical launch evidence is not live workload truth.

Manager expects source-provided live workload information containing:

- workload identity;
- current lifecycle;
- current placement;
- active process membership;
- supervisor/provider;
- Application Profile/Policy provenance;
- effective enforcement;
- active runtime overrides;
- quiescence classification;
- action availability.

Backend or Core restart reconstructs only what can be mechanically recovered.

---

# 19. Workload supervision and launch provenance

Use available native workload group and service supervision semantics on standalone hosts. Observe independently launched tasks and native service activations; preserve source identities, containment, start/exit, membership and restart evidence. Manager can supervise its own launched work through documented native operations, without pretending it owns every system process. Prime Exec is consumed in Prime mode when supplied; its Profile/Policy, generation and provenance apply only to Prime workloads.

---

# 20. Process identity and process domains

PID alone is never mutation identity.

Use the source-provided reuse-safe process identity. After backend restart, unknown continuity remains unknown until the source establishes it.

A process can `exec()` a different image without changing PID, so action-relevant process state must use revision domains/precondition tokens for instance lifecycle, image state, ownership, workload membership and operation availability.

Telemetry has its own sample sequence.

Processes may expose scoped PID aliases across namespaces. The responsible native or Prime source supplies the canonical process-instance identity.

---

# 21. Portable process state, ownership and containment

Use a portable lifecycle state plus optional backend-native detail. Linux-specific states such as ZOMBIE or UNINTERRUPTIBLE remain native detail rather than universal semantics.

Separate:

- application/component ownership;
- workload owner;
- initiator;
- execution account.

Account display names alone do not establish workload ownership.

Process parent/child ancestry remains within one process domain. VM/container/runtime containment is a separate execution graph.

Valid classification includes managed workload member, Host service, kernel/system process, unmanaged user process, runtime/provider helper, shared infrastructure and unknown/unattributed.

---

# 22. Workload membership

One process need not belong exclusively to one workload.

Represent primary membership, shared/provider infrastructure, Host-service infrastructure and unattributed relationships.

Shared infrastructure is not arbitrarily charged to whichever workload was observed first.

---

# 23. Service model

Separate:

- stable service definition;
- definition/configuration revision;
- 0..N activation instances;
- Provider/supervisor;
- persistence kind.

Persistence kind distinguishes persistent Prime services, transient workload supervisors, per-session/on-demand instances and Provider/guest services.

Use a portable service lifecycle plus optional backend-native detail.

Canonical activation policy may include BOOT, LOGIN, ON_DEMAND, EVENT, SCHEDULED, MANUAL and DISABLED.

Persistent activation change versions the service-definition/configuration authority. It does not mutate a transient runtime unit in place.

Service control scope distinguishes definition, one activation instance and all matching instances.

---

# 24. Summary/detail, completeness and pagination

Inventory tables use bounded cheap summaries. Rich detail loads on selection.

Detail may include full argv, rich provenance, environment, open files, sockets, policy depth, logs and diagnostics.

All truncation is explicit.

Completeness may be complete-for-source-scope, filtered, partially unavailable, truncated or Provider-degraded.

Pages of one inventory belong to one snapshot/revision. If the token expires, return `SNAPSHOT_EXPIRED` / `RESYNC_REQUIRED`; never splice different snapshots into one table.

---

# 25. Cross-projection references

Workload/process/service projections may be independently revisioned. Relationships can resolve to live, tombstoned or unresolved/stale targets.

Manager never repairs missing graph relationships by guessing.

---

# 26. Observation stream

Preferred model:

```text
snapshot → cursor → sequenced events
```

Freeze event IDs, sequence, cursor, heartbeat, replay, add/change/remove, tombstones, overflow, resync, subscription lease and cleanup.

Snapshot and stream must connect without an unobservable gap.

Delivery classes:

- telemetry — lossy/bounded with explicit gaps;
- lifecycle/state — stronger replay/reconciliation;
- Host action/audit — durability according to evidence policy.

Older clients may safely ignore allowed additive unknown event classes but must then mark interpretation partial.

---

# 27. Transport/framing

Transport/framing version is distinct from Core envelope, capability semantic version and payload/evidence schema version.

A backend may use in-process calls, bounded request/response or a framed stream while preserving workload/process semantics.

Slow/flooding telemetry must never starve control-plane actions.

Freeze queue bounds, subscription quotas, per-client concurrency/rate limits, diagnostics limits, frame/message/cardinality/nesting/string bounds, cancellation and slow-consumer behavior.

Malformed/ambiguous encodings are rejected before expensive processing.

---

# 28. Canonical serialization and version evolution

Cross-component digests use canonical typed serialization, not arbitrary JSON text.

Version axes:

1. Core envelope;
2. transport/framing;
3. capability semantic version;
4. request/response schema;
5. evidence/artifact schema.

Record supplied syntax, comparison and version negotiation; verify Manager compatibility.

Older clients may ignore explicitly safe unknown response fields. Older Core/Providers must not silently ignore unknown mutation/preflight fields that might contain safety semantics.

Unknown operation semantics remain unavailable.

Capability lifecycle remains INTRODUCE → COEXIST → DEPRECATE → prove migration → RETIRE.

Consume supplied machine-readable schemas/fixtures and prove Manager conformance.

---

# 29. Capability state and Provider lifecycle

Keep separate:

- supported;
- available;
- activation state;
- health;
- compatibility.

A capability may be healthy enough to activate but intentionally DORMANT.

Manager must not wake dormant Providers merely to populate a graph.

An operation binds the Provider/preflight environment it was prepared against. Provider replacement normally invalidates the action/preflight unless the contract explicitly declares equivalent safe failover semantics.

---

# 30. Provider-owned mutation

For Provider-owned targets, the Provider contract must define:

- identity/fencing token;
- authoritative commit boundary;
- action-ID propagation;
- idempotency/replay class;
- execution deadline/lease;
- cancellation behavior;
- reconciliation method;
- stable error code;
- evidence strength;
- Provider epoch continuity semantics.

If strong enough target identity/fencing does not exist, mutation remains unavailable.

Nested execution preserves one Host action/correlation ID end-to-end while each layer contributes its own operation result and revision.

---

# 31. Telemetry semantics

Freeze exact meanings for CPU, memory, swap, pressure, storage/I/O, network, GPU, thermals, power and energy.

Every percentage identifies its denominator, for example Host capacity, one logical CPU, assigned vCPU set, workload quota or memory limit.

Every metric states provenance such as native-source-observed, Core-observed, Provider-observed/attested, derived, estimated, shared, unattributed, unsupported or unavailable.

Every metric states accounting domain and whether it is summable with another metric.

Avoid double counting tmpfs, zram, integrated-GPU shared memory, VM/guest memory, Provider overhead or remote storage.

Historical graphs preserve denominator/provider/epoch discontinuities rather than drawing misleading seamless percentages.

---

# 32. Resource enforcement

Each effective control states its enforcement layer and strength, for example Host kernel, cgroup/workload, VM, guest, Provider, system clamp, external stricter lease; HARD, PROVIDER_ENFORCED, BEST_EFFORT, ADVISORY or UNKNOWN.

Manager distinguishes:

- declared Prime Policy;
- effective backend enforcement;
- inherited restriction;
- runtime override;
- Provider/external constraint;
- emergency clamp;
- unsupported declaration;
- out-of-band drift.

Requesting an enforcement property is not proof that it became effective. The selected backend performs mechanical readback where possible.

---

# 33. Resource mutation

Keep distinct:

- scheduler priority;
- CPU weight/quota;
- CPU affinity/cpuset/topology;
- memory/swap limits;
- process count/runtime duration;
- I/O weight/priority/bandwidth;
- storage quota;
- GPU policy;
- workload network/device policy.

CPU affinity uses scalable sets/ranges, not fixed 32/64-bit masks.

Scheduler priority uses bounded canonical intent plus backend detail; unsafe realtime classes require separate authority/proof.

Process-instance changes, running-workload overrides and persistent future-launch policy changes are distinct.

Persistent policy edits create one coherent new immutable revision using compare-and-swap against a base revision. `Revert` creates/selects a new revision rather than rewriting history.

If one shared Provider helper serves multiple workloads, per-workload control is available only when the Provider can isolate the effect.

---

# 34. Suspension semantics

Suspension can have multiple simultaneous causes.

Expose requested suspension intents, effective suspended state and active constraint sources. Clearing one cause does not imply that the workload resumed if another still holds it suspended.

---

# 35. Quiescence

Report transition blockers, workload state and source coverage. In standalone mode consume the native OS/service mechanisms that expose blockers and use supported typed operations. In Prime mode consume the Prime transition authority. Never infer a globally safe reboot, update or rollback from incomplete observation.

---

# 36. Typed host action model

There is no generic arbitrary-command executor.

Typed capability requests share common Host Action metadata/evidence.

The client adapter allocates an operation ID before first submission, according to the source interface.

The selected backend binds action ID to Host, client instance, target and canonical request digest. Same ID + different request is conflict.

Action descriptors include target scope, availability, stable unavailable reason, risk class, preflight support, replay/reconciliation class, cancellation, expected postcondition, disconnect scope, evidence durability class, rollback/revert support and limitations.

Prefer absolute desired-state requests (`STOP`, `SUSPEND`, `SET_CPU_WEIGHT=200`) over toggle/increment verbs.

`ALREADY_SATISFIED/NO_CHANGE` is a truthful success class when no transition was needed.

---

# 37. Preflight and authoritative commit

Preflight is read/analysis, not target mutation.

A preflight receipt binds the action/request, target, relevant precondition tokens, Provider/epoch, placement revision, capability version, request digest, expiry and Provider fencing state.

Receipts are action-bound unless explicitly declared reusable.

Precondition tokens are opaque source-owned values; Manager does not assume integer revision arithmetic.

The responsible backend validates current identity and preconditions before performing a typed native or Prime operation, then observes the resulting state through its owning source.

---

# 38. Operation admission and completion

Distinguish a requested operation, accepted work, dispatch, observed completion and unknown final state. Preflight does not execute the operation. Once work is accepted, track the result using the source-provided operation identity. A completed effect needs a new remediation request if it must be reversed.

---

# 39. Action deadlines, cancellation and concurrency

UI/network timeout is distinct from action execution deadline.

Distributed actions carry an authoritative bounded execution lease/deadline.

Cancellation is not rollback and succeeds only before commit when supported.

Closing Manager does not cancel accepted work.

Conflicting actions are serialized, fenced or rejected with conflict. Multi-phase actions must not interleave nondeterministically.

Composite actions preserve phase evidence and revalidate definition/Provider state between phases.

---

# 40. Host Action Evidence

Evidence includes:

- action ID;
- Host/boot/Core epoch;
- Provider/execution path;
- initiator and calling client/system source;
- upstream correlation;
- target and preconditions/fences;
- request digest;
- timestamps/sequences;
- phases;
- requested/effective values;
- resulting state/revision;
- evidence strength;
- stable result/error;
- limitations.

Evidence strength distinguishes Core-observed, Provider-attested, postcondition-reconciled, commit-proven, state-matches-without-proven-causality and UNKNOWN.

Non-human actors such as update controller, watchdog, Grid-Knight or remote client are represented explicitly rather than flattened to a user actor.

---

# 41. Operation history and reconciliation

Manager consumes source-owned operation history and results. Distinguish an expired historical result from an unknown operation and from a current failure. Do not replay uncertain effects or infer completion from a lost response. History remains source-owned; Manager-local display history is bounded and non-authoritative.

---

# 42. Expected disconnects

Actions may intentionally disconnect:

- MANAGER_CLIENT;
- CORE_CONTROL_CHANNEL;
- GRAPHICAL_SESSION;
- PROVIDER_LINK;
- REMOTE_HOST_LINK;
- HOST_REBOOT;
- HOST_POWER.

Each scope has explicit reconciliation semantics.

For reboot/recovery/Core replacement, consume the source-provided persistent operation result and reconcile after reconnect.

Where a handoff/action ID can be carried across boot, use it. Otherwise the selected source may prove that a later boot happened without falsely claiming that this particular action caused it.

After backend restart, Manager queries the source for the recorded action result instead of redispatching accepted work.

---

# 43. Retry and read-after-write

Unknown final state, timeout or lost response is a retry fence, not a reason to repeat a destructive request.

Reconcile first.

Where possible, completed action evidence returns resulting object revision/state and event correlation cursor so Manager can reconcile a lagging observation stream.

---

# 44. Risk and confirmation

Show the exact target and expected impact of disruptive or destructive operations and request explicit operator confirmation. Refresh stale target and preflight information before submission. Manager self-targeting actions use the source-provided expected-disconnect semantics or remain unavailable.

---

# 49. Logs and history

Structured native or Prime source state/events are authority; logs are diagnostics. Queries are bounded and cursor-based, with explicit source, Host, observation time, revision and expiry. Expired snapshots resynchronize rather than combine different revisions. Persistent Host history is source-owned; release subscriptions when views close.

---

# 50. Reports and artifacts

Build reports from available source facts. Large diagnostic captures use source-provided artifact references with identity, size, provenance, retention and availability. Keep exports bounded and report missing or expired data explicitly. Manager does not implement a platform artifact subsystem.

---

# 51. Resource locators

Do not model executable location as one Host pathname.

A locator may represent Host file, content-addressed admitted artifact, container file, guest file, remote Provider resource or unavailable locator.

Separate REVEAL, OPEN, READ, FETCH and EXPORT capabilities.

For local files, locator actions revalidate object identity rather than trusting stale pathname strings through replacement/symlink races.

---

# 52. Manager resource posture and preferences

Manager must remain responsive under pressure with bounded CPU, memory, I/O, telemetry and display-history cost. Shed optional detail before essential inspection. Restore the presentation after restart. Persist ordinary UI preferences through the supplied application-state interface or fall back to memory-only defaults. Do not invent a platform policy class.

---

# 53. PM0 deterministic proof assets

Provide deterministic Manager-local fixtures and fake/replay native and Prime adapters for normal Host/workload/process/service state, stable identity and PID reuse, process image change, service revision change, placement migration, Core/Provider restart, unknown enum/version, stream replay/gap/overflow, invalid strings, large counters, unavailable history and conflicting or duplicate operation results.

Test malformed data, nesting/cardinality bounds, serialization and schema/version evolution. Fixtures demonstrate Manager behavior, not live upstream capability.

---

# 54. Contract amendment protocol

If physical/implementation evidence disproves a frozen PM0 contract:

```text
STOP affected work
→ preserve failing evidence
→ identify exact contract/version
→ do not implement a private Manager workaround
→ route upstream contract defects to their owner
→ correct Manager-owned contracts
→ assign compatible/breaking version
→ review
→ freeze
→ migrate consumers
→ re-prove
→ resume
```

Historical proof remains bound to the exact old schema/version.

---

# 55. PM0 dependency matrix

Map each feature to source owner, available or required capability, capability version/schema where supplied, expected operation/result semantics, evidence class, dependency status, degraded fallback and Manager phase. Do not infer availability from a planned interface or assign upstream implementation to Manager.

---

# 56. PM0 exit gate

The historical PM0 freeze remains evidence for the original functional models. The standalone scope amendment updates gates 2 and 23; their native implementation delta must be independently reviewed and proven before PM1 closes. No historical proof is promoted to native qualification. IDs retain their original numbering.

1. all machine fields/actions have explicit source owners;
2. Manager-facing typed capability interfaces cover native host and Prime adapters;
5. workload identity, supervision and lifecycle semantics are frozen;
6. execution-path/domain semantics are frozen;
7. stable target identity and revision checking are frozen;
8. Provider operation results and reconciliation semantics are frozen;
9. observation transport and stream semantics are frozen;
10. summary/detail, completeness and pagination are frozen;
11. telemetry/accounting/denominator/provenance semantics are frozen;
12. resource enforcement/constraint semantics are frozen;
13. workload quiescence and transition blocker reporting are defined;
14. action IDs, preflight, results and idempotency are frozen;
15. action concurrency and expected-disconnect semantics are frozen;
19. version/schema evolution is frozen;
21. deterministic Manager presentation and replay fixtures exist;
22. functional invalid-data and boundary tests exist;
23. Manager implements supported native host interfaces in standalone mode and consumes Prime-owned interfaces in Prime mode;
24. relevant capability interfaces remain reusable by Terminal/Shell;
25. Manager delivery boundary is resolved without owning Prime OS release implementation;
26. owner freezes functional PM0;

---

# PM1 — Operator First Light

## Goal

Deliver a genuinely useful standalone Manager on Ubuntu/Linux backed by live native system observations and supported controls. The Prime adapter is a separate integration target; it is not a milestone prerequisite.

No static proof dashboard counts as completion.

---

# 57. Overview

Show at minimum:

- Host identity and lineage/rebind state;
- hardware model and architecture;
- OS/kernel identity and version; Prime generation/image digest/channel/source revision in Prime mode;
- kernel identity/version;
- Manager backend identity/revision; Prime Core build/revision in Prime mode;
- Host uptime and boot/Core epoch;
- capability compatibility, activation and health;
- CPU, memory, GPU, storage, network, thermal and power/energy headlines where supported;
- workload/process counts;
- service health;
- platform update/recovery summary where supported;
- important action failures.

---

# 58. Workloads — default view

Show:

- workload identity;
- application;
- workload owner;
- initiator;
- runtime/backend;
- workload architecture and Host architecture;
- translation layer where used;
- execution path/placement;
- Provider;
- Profile/Policy revision;
- generation;
- portable lifecycle;
- start/uptime;
- process count;
- CPU/memory/I/O/GPU/network where available;
- metric accounting domain;
- declared/effective limits and constraint provenance;
- quiescence;
- action availability.

Remote/guest metrics must remain visibly scoped and non-summable with local Host totals unless the selected source explicitly establishes disjoint accounting.

---

# 59. Processes

Show:

- stable process identity;
- execution domain;
- scoped PID aliases;
- portable lifecycle and native detail;
- executable identity strength;
- observed executable/resource locator;
- safe argv display;
- workload/service relationship;
- Prime owner/initiator where available;
- execution account;
- parent/children within domain;
- execution containment breadcrumb;
- CPU/memory/I/O/thread count;
- action availability.

Visible process title/argv is not proof of executable identity.

---

# 60. PM1 process/workload controls

Where safe authority exists:

- graceful terminate;
- force-stop;
- terminate process tree;
- terminate workload;
- suspend/resume;
- scheduler priority;
- CPU affinity.

Unsupported execution domains remain explicitly read-only.

UI actions bind stable object identity, never row position. Paused display/history/tombstone views must re-resolve current target and rerun required preflight before any action.

---

# 61. Performance

Show:

- total CPU and per logical CPU;
- memory and pressure;
- GPU and dedicated/shared memory where available;
- storage throughput;
- network throughput;
- thermal state;
- power/energy where available;
- bounded session-local history;
- denominator/provenance/source continuity.

---

# 62. Hardware

Consume hardware facts from the selected native or Prime backend:

- system/board/firmware;
- CPU;
- RAM;
- PCI;
- GPU/display;
- storage;
- Ethernet/Wi-Fi/Bluetooth where available;
- USB;
- audio/input;
- thermal sensors;
- virtualization;
- driver binding;
- device assignment/passthrough where known.

Manager does not reverse-parse presentation strings into quantitative authority or independently decide hardware health from external vendor specs.

---

# 63. Storage

Consume native storage facts or Prime Storage Intelligence in Prime mode:

- device/mount topology;
- total/used/free/available/reserved;
- generation/recovery reserve;
- logical/allocated/shared semantics where available;
- throughput/pressure;
- foreign-filesystem state;
- zram/swap backing truth;
- limitations.

---

# 64. Network

PM1 baseline:

- interface identity;
- link/carrier;
- classification;
- throughput;
- packet/error/drop facts where available;
- driver;
- assignment/context;
- limitations.

Raw MAC/IP configuration and ordinary Wi-Fi/IP configuration remain Settings/Shell or later supported diagnostic projections.

---

# 65. Thermals / Power

Thermals show sensor, source, temperature, status, throttle and thresholds where mechanically known.

Power/Energy initially lives in Overview/Performance/Hardware and shows only supported facts such as source, battery health/charge, measured power or energy.

---

# 66. Services

Show:

- stable service definition;
- definition revision;
- persistence kind;
- activation instances;
- portable lifecycle/native detail;
- activation policy/reason;
- owning component/Provider;
- workload/process relationship;
- restart count with reset epoch;
- last completion/failure;
- restart policy;
- dependencies;
- bounded logs.

Actions include start, stop, restart and persistent activation-policy change where supported.

---

# 67. Drivers

Show device, driver identity/version where known, Provider/component owner, current binding and health and limitations.

Driver mutation is not PM1-required.

---

# 68. Prime integration surface

When running with the Prime adapter, show the following Prime-specific information. On standalone hosts, this surface is replaced by ordinary host/platform health and identity and does not gate PM1:

- Host ID/lineage;
- current/retained generation summary;
- Core identity;
- HEALTH_PROVING / KNOWN_GOOD;
- capability/Provider graph;
- activation state/health;
- Application Profiles and compatibility;
- Workload Policies;
- declared/effective enforcement;
- runtime/backend/provider ownership;
- quiescence blockers;
- recovery reserve;
- update/recovery state.

---

# 69. Action / Evidence drawer

Show available action evidence with action ID, initiator/system source, target Host/domain, target/preconditions, phases, stable result, evidence strength, resulting state and limitations.

Examples include SUCCESS, FAILED, DENIED, ALREADY_SATISFIED, PARTIAL, COMMITTED_EXPECTED_DISCONNECT and UNKNOWN_FINAL_STATE.

---

# 70. PM1 accessibility / operator mechanics

Require:

- keyboard-complete operation;
- visible focus;
- semantic labels;
- DPI/text scaling;
- reduced motion;
- non-color-only status;
- row virtualization;
- stable sorting;
- configurable columns;
- search/filter;
- copy handling;
- display pause;
- persistent selection;
- tombstones.

---

# 71. PM1 exit gate

PM1 exits when the standalone Ubuntu/Linux application uses live native inventory, workload grouping/supervision, process and service state, performance sampling and histories, hardware/accessories, storage, network and power observations; supported typed operations produce observed results; resource domains remain scoped; absent optional capabilities degrade explicitly; operator mechanics, accessibility and distress requirements pass. Prove real disposable process and service operations, not just mock replies. Prime-only fields and missing Prime Core are not blockers. The native contract amendment must be reviewed and proven. Do not close on fixture data alone.

---

# PM1.5 — Adversarial Physical & Contract Proof

## Goal

Prove the standalone native PM1 application on KRATOS and deterministic provider/runtime fixtures under normal, high-load and failure conditions.

No inferred PASS states.

---

# 72. Normal physical proof

Prove Manager launch, Host/software identity, workload lifecycle/provenance, process membership, hardware/accessory agreement, actual CPU/memory/GPU/storage/network/thermal responses where physically available, terminate/force-stop/tree/workload stop, suspend/resume, priority/affinity, service lifecycle and effective enforcement readback. Verify unavailable operations are represented accurately.

---

# 74. Provider fixtures

Prove stale target fence rejection, wrong Provider epoch, replacement, duplicate action with changed request, execution deadline, unavailable or inconsistent result, restart without continuity and read-only degradation when the source cannot support mutation.

---

# 75. Action lifecycle fault injection

Inject failure before submission, after acceptance, before dispatch, after dispatch before response, after commit before final result, after final result before client delivery, after Manager closes, during backend restart and across Host reboot where relevant. Prove truthful reconciliation and no client-initiated duplicate effect.

---

# 76. Race / concurrency proof

Include:

- PID reuse;
- process `exec()` change;
- ownership change;
- service-definition update;
- placement migration;
- Provider switch;
- fork during tree termination;
- conflicting Manager/Terminal/system-client actions;
- multi-phase restart conflict;
- high reader concurrency.

---

# 77. Stream / parser proof

Include:

- high event rate;
- slow reader;
- duplicate delivery;
- gap/replay/overflow;
- snapshot/cursor expiry;
- leaked subscription cleanup;
- Core/Provider restart;
- unknown event class;
- invalid UTF-8;
- bidi/control strings;
- >2^53 values;
- duplicate keys;
- large nested/cardinality payloads;
- version/enum evolution;
- canonicalization consistency across Rust/native/TS;
- framing/schema fuzzing.

---

# 78. History and report proof

Test stale views, expired cursors and artifacts, bounded logs/history, export provenance, missing source data and accurate report assembly. No history is promoted to current machine state.

---

# 79. Distress / observer proof

Test:

- CPU saturation;
- memory pressure/OOM competition;
- I/O saturation;
- nearly full/read-only Manager-local storage;
- process churn;
- service crash storm;
- Provider degradation;
- telemetry flood.

Manager sheds optional work before essential inspection/control.

Opening Manager must not unnecessarily wake GPU/VM/runtime/Provider/storage or other dormant optional machinery.

---

# 80. Hotplug and operation-result proof

Where physically available, prove USB/network/display/hardware-graph/device-assignment changes live without Manager restart. Exercise unavailable, full, read-only or inconsistent source history, restart, schema change and expired results. Manager reports limitations and reconciles uncertain outcomes rather than redispatching.

---

# 81. Proof classes

Each requirement is one of:

- PHYSICALLY_PROVEN;
- CONTRACT_FIXTURE_PROVEN;
- NOT_APPLICABLE_ON_HOST;
- NOT_YET_PROVEN.

No absence of KRATOS hardware becomes an inferred PASS.

If evidence disproves PM0 semantics, invoke the Contract Amendment Protocol.

---

# PM2 — Deep System Control

## Goal

Reach professional standalone system-management depth through native backends. Keep Prime-specific integration separate.

---

# 82. Deep process/thread inspection

Where supported:

- process CPU/history;
- thread list and stable thread-instance identity;
- thread CPU;
- open files/deleted-open files;
- memory maps;
- working directory;
- sockets/listeners;
- detailed I/O;
- page faults/context switches;
- swap;
- limits;
- OOM history;
- crash/exit reason;
- GPU engines/VRAM;
- process/network attribution.

Detail is shown only where the source provides it.

---

# 83. Startup & Background

Add an operational sub-surface for boot/login/event/scheduled/on-demand activation, Workload Policy background activation, startup/resource impact, component owner and change authority.

---

# 84. Deep resource controls

Implement supported native resource controls with effective readback; use Prime capabilities in Prime mode:

- CPU weight/quota/cpuset;
- memory/swap;
- process count/runtime duration;
- I/O weight/bandwidth;
- storage quota;
- GPU policy;
- workload network policy.

---

# 85. Deep services/storage/network/hardware

Add service dependency/failure graphs, richer event history and resource attribution.

Use supported native storage/device facilities for health, SMART/NVMe, wear, ownership and open-deleted storage; use Prime Storage Intelligence in Prime mode.

Add network connections/sockets/listeners/policy where supported; ordinary network configuration stays Settings/Shell.

Add hardware operational facts such as negotiated USB/PCIe link, storage health, firmware, battery cycles, fan state, assignment/passthrough and throttle/constraint where the selected backend can mechanically support them.

---

## PM2 exit gate

On standalone Linux, prove deep process/thread/file/map/socket/I/O inspection, startup and service management, applicable native resource constraints and observed readback, and supported storage/network/hardware detail. Prove applicable real effects on disposable controlled targets; optional unsupported hardware and operating-system capabilities have explicit limitations and evidence. Complete PM1 and PM1.5 proof before accepting PM2. The Prime adapter may remain pending without blocking standalone PM2. Other OS adapters have independent acceptance matrices.

---

# PM3 — Prime Intelligence

## Goal

Integrate the complete standalone Manager with Prime-specific workload, component, generation and recovery intelligence. Keep ordinary host functionality available without Prime.

---

# 86. Prime-native workload intelligence

Expose application, workload, launch, initiator, Profile, Policy, effective enforcement, runtime, backend, translation, execution path, Provider, component, generation, compatibility and quiescence.

Profile or policy changes should identify affected workloads and resulting state where reported.

---

# 87. Component ownership

Once Prime P2 exists, distinguish image-owned material from component-owned applications/services/runtimes/Providers/capabilities and show component identity/version/publisher/channel/update source.

Manager does not become the component transaction engine.

---

# 88. Generation / recovery intelligence

Expose current/retained/STAGED/BOOT_TRY/HEALTH_PROVING/KNOWN_GOOD/rollback/recovery state, update preflight, storage reserve, quiescence blockers and in-flight action blockers.

Generation/recovery mutations become visible only after Prime OS separately earns/proves those capabilities. Manager maturity alone never makes an unavailable OS action available.

Emergency Host recovery outranks Manager-version compatibility.

---

# PM4 — Diagnostics & Incident Analysis

## Goal

Provide serious troubleshooting without giving Manager unrestricted debug/kernel authority.

---

# 89. Host timeline

Combine mechanical events while preserving source, source sequence, Host/Core/Provider epoch, receipt ordering, clock uncertainty and proven causal correlation.

Show explicit discontinuity markers for reboot, backend restart, Provider replacement, generation change, denominator/metric-semantic change.

Distinguish caused-by, mechanically-linked and temporally-correlated.

---

# 90. Diagnostics

Where the native or Prime backend exposes the required capability:

- process sample;
- thread/stack snapshot;
- wait/blocking analysis;
- scheduler delay;
- process dump;
- bounded Host diagnostic capture;
- hang/crash/performance capture.

Diagnostics declare invasiveness/cost and use preflight for target revision, pause effect, memory/storage and system pressure.

If cleanup fails after a pause/freeze-assisted capture, evidence reports the actual resulting target state.

Raw dumps/memory captures use the source-provided artifact interface and report retention and availability.

---

# 91. Export provenance

Every Manager-built report records Manager revision, Host/generation, source capability/schema/version, observation times, missing fields and limitations and relevant artifact digests.

The report is assembled from source-reported native or Prime facts, not a new machine authority.

---

# PM5 — Remote / Fleet

## Goal

Manage multiple supported Hosts while preserving each Host's source ownership.

Implement PM5 through supported remote provider interfaces for standalone and Prime hosts. No Prime-only transport prerequisite.

---

# 92. Remote Host discovery and identity

Each Host remains its own source of machine state. Show immutable Host identity, human-readable label, reachability and execution context. Discovery does not imply available control capability. Do not equate matching labels or account names across Hosts.

---

# 93. Fleet capability and batch semantics

Capability negotiation is per Host.

A fleet action resolves a fixed target-set snapshot/digest before confirmation.

Hosts that are incompatible/offline/denied remain explicit and are not silently removed from the result.

One central confirmation does not establish operation availability on each Host.

Results are per Host and may be PARTIAL.

---

# 94. Remote retry, stale data and time

Remote operations use the same source-provided action identity, target revision, idempotency and reconciliation semantics. Unreachable Host means mutation unavailable; no hidden destructive queue. Mark cached data stale and preserve Host-local ordering and clock quality. Standalone machines remain distinct native Providers rather than fake Prime Hosts.

---

# Cross-phase gates

# 95. Authority gate

Manager owns its native providers while respecting the host OS as underlying authority. Prime-owned capabilities remain Prime-owned.

# 96. Identity gate

Every mutable target has reuse-safe source identity and current-target checks in the responsible native or Prime backend. Otherwise mutation is unavailable.

# 97. Truth gate

Observed, Provider-attested, derived, estimated, stale, shared, unattributed, unsupported and unavailable remain distinct.

# 99. Resource gate

Measure Manager idle CPU/RAM, client adapter/renderer cost, baseline/detail telemetry, event processing, history, reconnect and diagnostic overhead.

# 100. Distress gate

Manager satisfies PM0-defined survival properties under pressure without outranking the host OS or recovery facilities.

# 101. Observer gate

Manager does not materially activate dormant machinery merely by observing it.

# 102. Compatibility gate

Every release records supported OS/runtime/backend versions, transport, capability and schema ranges; include Core envelope ranges for Prime integration.

# 104. Proof gate

No inferred PASS. Architecture contradiction triggers the Contract Amendment Protocol.

# 105. Host-survival gate

Manager failure may fail Manager product/release quality but does not automatically make Prime unable to boot/recover unless a deliberate generation-health policy explicitly says otherwise.

# 106. Recovery boundary

When the source interface or required operation results are unavailable, Manager reports the limitation. Native recovery tools or Prime Recovery remain independent fallbacks. Manager is not a replacement recovery environment.

---

# Release model

# 107. First delivery

Deliver an independently usable standalone Manager through Builder after Linux PM1/PM1.5 qualification. Continue PM2 to complete deep native control. Preserve already-proven Prime P1; later integrate the same Manager application into an eligible Prime generation. No dependency on Prime package delivery for standalone release.

---

# 108. Manager release identity

Record exact source revision, artifact digest, supported OS/backend/runtime versions and capability/schema compatibility matrix. Prime delivery additionally records Application Profile/Workload Policy revisions and compatible Core interface versions.

---

# 109. P2+ component delivery

After Prime component/package delivery exists, the independently maintained Manager may also be delivered as a first-party component. A Manager package must not patch image-owned Prime Core merely to obtain a missing capability.

# 110. Cross-roadmap cleanup

Prime Terminal also contains sequencing language around the first daily-usable Prime installation. That wording should be reconciled separately with frozen Prime OS P1 authority. Manager and Terminal do not expand P1.

---

# First production baseline

The functional roadmap and native contract amendment are frozen; required live native capabilities are implemented and proven; PM1 and PM1.5 pass; falsified contracts have been amended and re-proven; the exact Manager artifact and compatibility matrix are reproducible; supported mutations report truthful results and reconcile required failure boundaries; resource accounting, distress, accessibility and Host survival are proven. Unavailable optional capabilities remain explicit.

---

# Engineering execution sequence

1. Freeze the functional Manager roadmap and reconcile the approved UI.
2. Inventory native host interfaces, recover existing shared components, define native provider mappings and keep Prime-specific dependencies separate.
3. Build deterministic presentation and fake/replay fixtures.
4. Review, freeze and prove functional PM0 requirements.
5. Build and qualify the standalone PM1 application and native Linux backend; preserve the Prime adapter for later integration.
6. Prove PM1 live behavior and operator controls.
7. Run PM1.5 physical and functional failure/concurrency proofs on KRATOS.
8. Amend, review, freeze and re-prove falsified contracts.
9. Freeze and deliver the first production Manager baseline through Builder.
10. Complete standalone PM2 using native APIs; qualify additional platform backends and integrate the complete application with Prime; progress PM3–PM5 by their own gates.

Cookpit and Tenfold perform bounded Manager-local implementation and proof under the responsible session. Do not reassign fleet supervisor shifts or implement unrelated platform subsystems.

---

# Independent review mandate

Review against the functional roadmap: source ownership, workload/process/service and nested execution identity, Provider compatibility, action lifecycle and reconciliation, expected disconnect, resource accounting, telemetry provenance/denominators, transition blockers, restart behavior, schema evolution, observer cost, distress, accessibility, delivery compatibility and per-Host fleet results. Falsify unsupported claims rather than expand project scope. Verdict: PASS, NEEDS WORK with exact deficiency, or BLOCK with exact contradiction and evidence.

---

# Permanent final rules

> **Prime Manager is independently usable through its native providers; Prime integration is optional for standalone operation.**

> **Workloads are the preferred managed abstraction where supported; processes remain available as mechanical truth.**

> **Execution can be nested and Provider-owned; mutation guarantees follow the authoritative layer, not Linux assumptions.**

> **No strong target identity/fence means no mutation.**

> **Every Host action has an identity before first submission.**

> **Unknown action outcome requires reconciliation before retry.**

> **An accepted operation is tracked to a source-reported result or explicit unknown state.**

> **Manager display cache does not substitute for source-owned persistent machine evidence; native backend operation history records only facts it can substantiate.**

> **Remote/guest resource values never silently enter local Host totals.**

> **Percentages always identify their denominator.**

> **Declared policy, effective enforcement and external constraints are different truths.**

> **Persistent Profile/Policy/service-definition changes create/version authority rather than rewriting history.**

> **Manager remains useful under machine pressure without becoming more critical than the host OS.**

> **A frozen contract disproven by evidence is amended and re-proven; Manager never privately patches around it.**

> **When Prime does not know, Manager reports UNKNOWN.**

---

# Current disposition

**Roadmap scope:** FUNCTIONAL MANAGER ONLY.
**PM0 implementation:** CLOSED — functional baseline and receipt in docs/PM0_FREEZE.json.
**Next engineering frontier:** PM1 standalone native Linux backend and live application, then PM1.5 and PM2 on KRATOS. Prime-specific integration follows independently. PM0 historical freeze retained; native contract delta requires review and proof. No Prime OS prerequisite.
**Documentation rule:** update this roadmap when authority changes; do not create competing roadmap copies elsewhere.
