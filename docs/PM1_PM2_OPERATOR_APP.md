# Prime Manager — PM1 / PM2 operator application

Status: PM1 OPEN; PM1.5 OPEN; PM2 development candidate, not accepted.

**Owner scope clarification:** The evidence below describes the earlier Prime-only implementation and its adapter limits. Those limits are not standalone product blockers. The current ROADMAP.md requires the same Manager application to work independently on Ubuntu/Linux first through a Manager-owned native backend, with additional supported PC backends qualified separately. Prime is an integration/delivery target. The existing UI, models and Prime adapter are reused; native source and typed-control implementation, real native proof and Builder packaging remain outstanding.

The frozen PM0 baseline remains canonical. The native Manager application is implemented using the already-installed GTK 3 / WebKit 4.1 window runtime and the existing Node.js model implementation. It reuses the approved glass stylesheet and navigation icon paths, not the historical sample rows or chart data. There is no new local HTTP server or host collector. Launch the source application with:

```sh
/usr/bin/python3 app/desktop/manager.py
```

The existing Prime convention is PRIME_CORE_SOCKET (default /run/prime/core.sock). An absolute alternate socket may be supplied using --socket. The native read helper uses only documented P1 GET routes, bounded response decoding and independent projection results. Refresh coalesces while a read is pending; source failure slows polling; closing the window stops its reader. No machine mutation path was connected in the reviewed Prime-adapter candidate.

## Source recovery and qualification boundary

Recovered Prime OS main c209d2178c83203626f0f9eda89682d796bd321d, crates/primed/src/server.rs and prime-contracts sources. Native P1 GETs: versions, host, capabilities, hardware, storage, health, applications and individual capability descriptors. The running KRATOS preview bridge is explicitly not production Prime Core: /run/prime/core.sock is absent, and /run/user/1000/prime-on-ubuntu/core.sock returns 404 for versions and host. No live workload/process/service inventory, supervision, telemetry streaming, process/service action, deep thread/file/socket inspection or resource-control source is supplied by this recovered P1 route set. This finding applies to the Prime adapter. Standalone Linux uses documented native host interfaces in its own Manager backend. Do not change Prime OS to close a Manager gate.

## PM1 implementation and remaining exit conditions

| Roadmap | Manager implementation | Proof boundary / remaining |
|---|---|---|
| 57 Overview | Native overview, source identity/health, available capacity, truthful missing metrics and histories | Prime adapter: production source absent; standalone native telemetry to be implemented |
| 58–60 Workloads/processes/actions | Frozen normalized inventory models bound to desktop view and selected stable row; source effects disabled | Fixture conformance; actual supervision and supported process control interfaces required |
| 61 Performance | Source capacity, per-row normalized named metrics, unavailable histories | Live sampling, graph history and source availability remain unproven |
| 62–65 Hardware/storage/network/power | Existing P1 hardware, mount, link, battery and thermal facts; source-provided device/mount detail and class groups | Isolated contract proof; physical P1 Core absent |
| 66 Services | Source definition/activation semantics and dependency detail in view | Actual activation inventory, lifecycle and logs source required |
| 67–69 Drivers, Prime and action evidence | Source hardware driver and capability status plus scoped generation state; pending operation interfaces unavailable | Live capability and action evidence integration remains |
| 70 Operator mechanics | Native launch, theme, navigation, search, sorting, bounded page rendering, columns, pause, selection preservation, historical selection, native clipboard and deep detail paging | Full keyboard, virtualization, distress and physical qualification outstanding |
| 71 PM1 exit | Not met | Real native source availability and live workload supervision are mandatory; Prime Core is not required for standalone closure |

## PM1.5

The isolated application launch and source fixtures are not physical machine-control proof. Live process/service operations, hotplug, resource pressure, actual source concurrency/restarts and real hardware agreement remain NOT_YET_PROVEN. No destructive machine operation was attempted.

## PM2 implementation and remaining

| Roadmap | Candidate | Remaining |
|---|---|---|
| 82 | Structured process detail families: threads, open files, maps, directory, sockets, I/O, faults, swap/limits, crashes, GPU and network attribution; target/source revision validation | Actual source adapters and live facts |
| 83 | Startup/activation view of normalized service definitions | Actual startup inventory, measured impact and supported changes |
| 84 | Source-reported resource constraint and effective suspension detail via existing PM0 models | Actual enforcement and supported mutation backend |
| 85 | Reported service dependencies; P1 USB speed, PCI identities/drivers, display modes, block properties, firmware and mount details | Live SMART/NVMe wear, sockets and richer event/accounting sources |

The application uses the supplied normalized model when available, not an invented upstream transport. PM1 and PM2 remain open. PM3 is not entered. Standalone application packaging will use the existing Builder after native source and runtime qualification; no installer has been generated. The approved reference and frozen roadmap gate wording remain unchanged.


## Follow-up qualification — 2026-11-30

Codex finding 4733756675 corrected: the Network link projection now uses Interface, Wireless, Carrier and Link state columns. Link observations never populate socket endpoint fields. Capability status is shown as reported status rather than an inferred root cause; generation state is read only from the scoped existing generation descriptor. Native copy, bounded deep detail pagination and same-source historical selection preserve the original display receipt. A populated Unix-socket contract fixture now exercises the real read helper and native desktop, including 81 storage rows, generation/link presentation and actual clipboard contents.

Recovered existing x86-64 primed binaries, including Prime-OS target/release/primed (SHA-256 5b44adcf3d011f21522bba6aebed2a4cb462eb664475507905d0ed08449911cf) and the P1 integration worktree binary (a41db8d1aae8ad7ea0ac4c8c3ba7caced9373659ddc0555947375823b322d3a8). These are existing artifacts, not independently release-admitted by Manager. The production startup path in c209d2178 requires a real bootc binding and generation seed; /usr/sbin/bootc, /usr/lib/prime/generation-seed.json and /run/prime/core.sock are absent on KRATOS. The previous physical UI harness from September used an isolated bootc fixture, and its input files are not present. No replacement production Prime binding or native collector was created in that historical candidate. Existing candidate worktrees were searched for workload/process/service/telemetry/resource/action/thread read or mutation routes; none were found in the examined P1, P2 and W8 source heads. Live supervision and deep control remain unresolved in the Prime adapter. Native supervision and deep control are now explicitly Manager-owned implementation work. No Prime OS change or activation performed.
