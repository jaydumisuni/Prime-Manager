# PM0 Manager-local functional models

Authority: functional ROADMAP.md §§11–26, 31, 36–44, 53–56. These modules define the client's normalized presentation model, not a Prime OS wire protocol, machine authority, or live source adapter. They are exercised by deterministic fixtures. The standalone backend amendment reuses these models through native providers. Prime-specific source bindings are adapter-specific, not universal runtime dependencies. The approved HTML remains unchanged.

| Model | Implemented behavior | Remaining integration |
|---|---|---|
| InventoryModel | Host/lineage/generation/boot/Core/Provider/incarnation/stream-domain binding; distinct workload/process/service/activation identity, execution path, ownership and relationships; atomic page assembly, bounded cursor traversal, exact decimal event sequence, replay window, tombstones, gap detection, stale/unknown state, source rebind | Actual capability-specific adapters, complete service/workload detail and timestamps, cross-source relationship resolution, UI integration |
| MetricHistory | Exact decimal counters, explicit units and denominator, source and accounting domain, observed/derived/estimated/shared/unavailable distinction, percentage calculation, counter resets, bounded series and explicit breaks | Actual source units/clock and metric-family adapters, accounting partition metadata, effective resource/constraint projection and graph rendering |
| OperationHistory | Local operation identity and source/target/revision/request correlation, bounded result tracking, duplicate request detection, conflicting result reconciliation, expected disconnect distinct from success | Actual supplied capability descriptors, preflight and submission adapter, source-owned concurrency/cancellation/result querying; no dispatch path currently exists |

The inventory model publishes only a completed snapshot. An event arriving during paging requires resync instead of dropping the event and publishing incomplete state. Model rows are detached from presentation callers. A PID is a display alias, not a target identity. The client does not sum distinct metric domains or invent an absent reading. Unknown operation results require source reconciliation, not a new request. Bounds are local fixture/presentation defaults, not negotiated platform limits. No live data or action support is inferred from these tests.

## P1 read compatibility, constraints and delivery

The pure P1 read adapter is based on Prime OS main c209d2178c83203626f0f9eda89682d796bd321d: existing versions/host/capabilities/hardware/storage/health endpoints and prime.system.status 1.0.0 within the capabilities response. Exact interface 1.0 only. The adapter rejects inconsistent Host/generation and hardware revisions. Unsafely representable P1 JSON numbers are unavailable rather than rounded. The storage summary uses source-reported local physical totals, not the sum of mount aliases. Link carrier is not internet reachability. The response timestamp is a source observation, not evidence of current freshness. This module is transport-independent and can be reused by Terminal/Shell without copying Manager UI logic.

Resource projection keeps declared values, contributing constraints, effective readback and enforcement strength separate. CPU affinity is topology-scoped ranges; the model does not calculate or apply effective policy. Suspension requests and actual state remain separate. Transition blockers and coverage reflect source-reported assessments; incomplete information cannot show SAFE.

Completed operation display records may age out at the local capacity limit. Pending and uncertain records are retained. Idempotency beyond the bounded presentation cache belongs to the supplied source operation interface; evicted result history is not an invitation to repeat an effect. A future submission adapter must allocate a fresh source-compatible ID for a new operation or query the source for a previous ID.

The delivery boundary is documented in PM0_MANAGER_DELIVERY.md. No package is attempted while Builder sees only proof scripts.

## Client integration and review corrections

The P1 read client accepts a supplied asynchronous read transport, issues only the known P1 GET routes, negotiates exact interface version, coalesces overlapping refreshes, bounds each reply and read wait, cancels on close, and retains independent panel results if another optional read fails or times out. The transport must honor its cancellation signal; Manager does not implement a new platform transport. JSON duplicate member names (including equivalent escaped names) are rejected before native parsing, with bounded depth, size, strings and cardinality.

The inventory model also bounds retained row/tombstone size and event replay size, not only counts. Detail selection is ticket-, source- and revision-bound. The operation model prepares source-supplied descriptors/preflight only when the target is current, the request matches and the source clock has not expired. It reports confirmation requirements, tracks source-declared conflict domains and cancellation intent, and does not dispatch effects. A completed operation is allowed to age out of bounded display history; source identity and reconciliation remain source-owned.

The functional presentation module drives thirteen pages from the 202-field/control inventory. It exposes normalized workload, process and service fixture rows, selected details and the supported P1 fields; all missing data are unavailable and all source actions remain disconnected. This is PM0 replay/presentation proof, not a live application or production UI. The approved HTML remains unchanged.

Codex finding 4733371631 (completed history retention) and 4733531882 (independent P1 panel failure) have specific regression cases in the candidate. A fresh exact-head review is required before acceptance.

## Final functional qualification scope

Inventory observations retain the supplied source observation timestamp, source monotonic clock/tick when present, local receipt time and limitations. Independent page/replay receipt times are not source-revision conflicts. Workload detail preserves launch, application/profile/policy revisions, runtime, architecture and completion class. Service definition and activation remain distinct, with definition revision, activation policy, persistence, restart count/reset epoch, dependency relations and last exit. Unknown optional fields remain unknown. Selection and operation preparation use bounded metadata instead of copying the full inventory.

The client metric vocabulary defines 28 normalized meanings across CPU, memory, swap, pressure, storage/I/O, network, GPU, thermals, power/energy and task count. Units and sample kinds must match; ratios require the supplied denominator identity. Metrics are non-summable by default, shared/unattributed values cannot enter a disjoint partition, and changes in partition break a graph series. These are local presentation meanings, not new platform collectors. Uncertain/conflicting operation results require an explicit source reconciliation response before a terminal result is shown.

The historical PM0 freezes these Manager-local meanings. PM1 implements and connects the native Linux backend to the actual application. Prime adapter integration is separate; native observations and effects require real native source qualification. Physical proof and actual artifact delivery are not claimed by PM0. Do not advance or declare a final freeze from a passing fixture campaign alone.
