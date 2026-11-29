# Prime Manager — PM1 / PM2 operator application

Status: PM1 OPEN; PM1.5 OPEN; PM2 development candidate, not accepted.

The frozen PM0 baseline remains canonical. The native Manager application is implemented using the already-installed GTK 3 / WebKit 4.1 window runtime and the existing Node.js model implementation. It reuses the approved glass stylesheet and navigation icon paths, not the historical sample rows or chart data. There is no new local HTTP server or host collector. Launch the source application with:

```sh
/usr/bin/python3 app/desktop/manager.py
```

The existing Prime convention is PRIME_CORE_SOCKET (default /run/prime/core.sock). An absolute alternate socket may be supplied using --socket. The native read helper uses only documented P1 GET routes, bounded response decoding and independent projection results. Refresh coalesces while a read is pending; source failure slows polling; closing the window stops its reader. No machine mutation path is connected.

## Source recovery and qualification boundary

Recovered Prime OS main c209d2178c83203626f0f9eda89682d796bd321d, crates/primed/src/server.rs and prime-contracts sources. Native P1 GETs: versions, host, capabilities, hardware, storage, health, applications and individual capability descriptors. The running KRATOS preview bridge is explicitly not production Prime Core: /run/prime/core.sock is absent, and /run/user/1000/prime-on-ubuntu/core.sock returns 404 for versions and host. No live workload/process/service inventory, supervision, telemetry streaming, process/service action, deep thread/file/socket inspection or resource-control source is supplied by this recovered P1 route set. Do not introduce direct host workarounds or change Prime OS to close a Manager gate.

## PM1 implementation and remaining exit conditions

| Roadmap | Manager implementation | Proof boundary / remaining |
|---|---|---|
| 57 Overview | Native overview, source identity/health, available capacity, truthful missing metrics and histories | Production source absent; live generation and workload telemetry not supplied |
| 58–60 Workloads/processes/actions | Frozen normalized inventory models bound to desktop view and selected stable row; source effects disabled | Fixture conformance; actual supervision and supported process control interfaces required |
| 61 Performance | Source capacity, per-row normalized named metrics, unavailable histories | Live sampling, graph history and source availability remain unproven |
| 62–65 Hardware/storage/network/power | Existing P1 hardware, mount, link, battery and thermal facts; source-provided device/mount detail and class groups | Isolated contract proof; physical P1 Core absent |
| 66 Services | Source definition/activation semantics and dependency detail in view | Actual activation inventory, lifecycle and logs source required |
| 67–69 Drivers, Prime and action evidence | Source hardware driver and capability facts available; pending operation interfaces unavailable | Live capability and action evidence integration remains |
| 70 Operator mechanics | Native launch, theme, navigation, search, sorting, bounded page rendering, columns, pause, selection preservation | Full keyboard, virtualization, copy, distress and physical qualification outstanding |
| 71 PM1 exit | Not met | Real source availability and live workload supervision are mandatory |

## PM1.5

The isolated application launch and source fixtures are not physical machine-control proof. Live process/service operations, hotplug, resource pressure, actual source concurrency/restarts and real hardware agreement remain NOT_YET_PROVEN. No destructive machine operation was attempted.

## PM2 implementation and remaining

| Roadmap | Candidate | Remaining |
|---|---|---|
| 82 | Structured process detail families: threads, open files, maps, directory, sockets, I/O, faults, swap/limits, crashes, GPU and network attribution; target/source revision validation | Actual source adapters and live facts |
| 83 | Startup/activation view of normalized service definitions | Actual startup inventory, measured impact and supported changes |
| 84 | Source-reported resource constraint and effective suspension detail via existing PM0 models | Actual enforcement and supported mutation backend |
| 85 | Reported service dependencies; P1 USB speed, PCI identities/drivers, display modes, block properties, firmware and mount details | Live SMART/NVMe wear, sockets and richer event/accounting sources |

The application uses the supplied normalized model when available, not an invented upstream transport. PM1 and PM2 remain open. PM3 is not entered. Actual application packaging will use the existing Builder after the required source and runtime qualification; no installer has been generated. The approved reference and frozen roadmap gate wording remain unchanged.
