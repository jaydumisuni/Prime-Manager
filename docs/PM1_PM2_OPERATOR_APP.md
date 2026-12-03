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


## Standalone native Linux implementation candidate

The corrected product roadmap was merged at 5b75f744b1278d7306ec6dec26bd33fb99c3951a. The default desktop entry point now selects Linux, without any Prime socket. Select the existing Prime integration explicitly with `--backend prime` or `--socket /absolute/path`.

Native source code is under app/providers. It collects bounded visible process instances (boot ID, PID, start ticks), cgroup membership, system/user systemd service and unit-file state, CPU counters, memory/swap, root filesystem accounting and mount topology, hardware and USB/input devices, network interfaces and native thermal/power facts. The common desktop view renders these observations with source-specific labels. Successive CPU and memory samples feed bounded display histories; per-process CPU rates use the process sample clock and one-logical-CPU denominator. No overlapping disk/network totals are inferred.

Selected process operations use a pidfd and current-target check, with observed exit or process state and explicit unknown results. Process details are on demand, including thread identities, file descriptors, memory maps, working directory, socket inode matches, I/O, faults/context switches, swap and cgroup constraint readback. Native systemd definition-level operations use canonical unit identity and a current descriptor, fixed start/stop/restart/enable/disable verbs, and post-operation readback. Native systemd does not provide atomic activation compare-and-swap in this path; unit operations are explicitly definition-level and are not proof that a particular activation was the sole cause of a later observed state. No automatic elevation or unrelated platform subsystem is introduced. Actions require an operator confirmation in the native window.

Proof candidates: tests/linux-view.test.mjs and tests/linux_native_proof.py (disposable child process only; systemd stale-descriptor fixture). These are wired into the existing Manager Tenfold campaign; no fleet reassignment. KRATOS/Oracle connectivity is unavailable in this session, so none of these new proofs is claimed to have executed. The earlier 64-test / 16-job result belongs to the prior Prime-adapter implementation, not this native backend.

Remaining before standalone PM1/PM1.5/PM2 closure: exact-head independent review, execute the native and existing regression campaigns on KRATOS, prove the native GTK window with live observations and controlled disposable service operations, complete workload supervision and workload/tree actions, priority/affinity and applicable writable resource controls, fuller telemetry and per-device history, device classes and hardware/deep inspection coverage, accessibility/distress qualification, and Builder package/launch proof. Missing Prime Core is not a standalone blocker. Windows and other platform providers remain separately unimplemented. No new milestone acceptance or native release is asserted here.


## Native resource mutation and physical qualification — 2026-11-30

The prior Oracle outage is resolved. See PM1_PM2_NATIVE_QUALIFICATION.json for exact source/review binding and hashed proof receipts. Runtime resource controls use native systemd properties and independent cgroup-v2 readback, not direct Prime Core requests. CPU weight/quota, memory high/max, swap max and task max passed on a uniquely named disposable user service. The same service passed enable/disable/start/restart/stop and freeze/thaw. Actual CPU throttling and task-count rejection were observed. A real native GTK/WebKit window on KRATOS selected a live service, applied a task limit, independently verified the kernel value, observed CPU history and deep process detail, and displayed its operation receipt. All disposable test artifacts were cleaned. The display was isolated with Xvfb; this is not a physical GPU/display-hotplug proof.

The user manager delegates cpu, memory and pids; cpuset and io are not delegated at this scope. Do not infer machine-wide absence or successful mutation of those controllers. Runtime-duration, storage-quota, GPU and network-policy controls remain incomplete/unqualified. Broad PM1/PM1.5/PM2 acceptance remains open; the proven resource and native desktop subgates are closed for the tested scope. Keep full physical requirements and optional capability distinctions intact. Builder now discovers the real application entry point but no Linux package target has been configured or executed. No Prime OS changes.

## Director-led PM1.5 simulated qualification — 2026-12-03

PR #9 merged at 5d504044e4d17ea9f94edf9b5fa83f3f3149fb2d following exact-head regression and zero independent review findings. The current record is [PM15_SIM_QUALIFICATION.json](PM15_SIM_QUALIFICATION.json). It binds that source to the Cookpit Director-led SIM campaign, three Tenfold workers, Ptah evidence and Sergeant assurance.

The expanded campaign exercised frozen Manager code over synthetic Linux sysfs/procfs, not a substitute implementation. Replay and reordered checks each passed 57/57; holdout passed 63/63 (six additional combined cases). All 177 executions passed, covering 63 distinct cases. The repeated Director run reproduced its result files byte-for-byte with exit code 0; source bindings remained stable. SRG APPROVE with no required actions after explicit manifest-base and regression-test corrections. Formula was source-bound as a donor, not separately executed. SRG assurance was deterministic; model support unavailable.

The enumerated hotplug, thermal/DRM, telemetry, history, pressure/observer and distress observations are CONTRACT_FIXTURE_PROVEN. Physical access is deferred because the operator is away from KRATOS; USB/network/display baseline agreement already exists, not physical transition evidence. No physical device transition, live GPU engine-time response, saturation, full GUI selection transition or broader untested stream/fault/history obligation is promoted by the simulation. PM1.5 remains OPEN for those requirements; work may continue without treating physical absence as an implementation blocker. Prime OS is unchanged.

### Native desktop transition follow-up

Source a99ccae8e63f0b275a0b9b7f5e519c4a2505fe8c corrects same-row service activation replacement and source/client/provider transition continuity. The actual native desktop on a disposable Xvfb display passed 23 selection/lifecycle assertions plus an independent no-native-request check. The expanded Director-led campaign passed 81/81 replay, 81/81 reordered and 87/87 holdout (249 executions, 87 distinct checks). The three Tenfold workers completed sequentially, Ptah saved the receipt, exact rerun reproduced all three result files byte-for-byte, and SRG approved the campaign with no actionable findings. The existing qualification ledger contains the source bindings, individual desktop results and hashes. This closes the enumerated desktop transition fixture gap, not physical device transitions or full PM1.5.

### X-Ray native-host donor assessment (2026-12-03)

Source reviewed in TTG-Device-X-Ray's native-host worktree, committed generation bc47ca071814b47b32108da0b601053319ef5c55, including docs/native-host-hardware.md, host_hardware.py, host_live.py, host_firmware.py and host_detail.py. This is a candidate development branch, not a released runtime dependency. The preceding KRATOS report native-host-interrupt-20261203.json is generation-bound to 4ec9f9b119464f2f40cdd9db2b46940b5f4bfc02d929d0dd21c0a87e8c978a8c, not the later memory-timing source. No raw host reports copied into this repository.

Manager now reports live SMBIOS chassis/board/BIOS context and independently distinguishes OS-visible battery, complete enumeration with none observed, and unknown coverage. Desktop expectation is not physical absence proof, and a desktop can still have power supplies/battery devices reported. KRATOS: SMBIOS 3 Desktop, HP 290 G4 Microtower PC, board 8948, AMI F.40, no OS-visible battery. Fan sensor absence is a separate observation, not a consequence of desktop form factor.

Recommended donor scope for subsequent qualification:
- Board/BIOS, CPU package/core topology, device paths and driver bindings: share compatible read-only observation semantics; Manager retains its own live source identities.
- SMBIOS memory inventory and direct SPD/factory timing: preserve firmware-rated, configured, CRC-verified factory and actual controller values separately; no physical slot inference. X-Ray's latest documented real scan covers one direct SPD endpoint of two populated slots.
- PCI/MSI/IRQ/IOMMU, ACPI/Devicetree resource topology and display joins: explicit selected detail/diagnostics, not repeated full scans. Firmware declarations and OS allocations remain distinct.
- Cross-platform Windows and Catalina adapters and ARM64 guest proofs: reusable donor reference for future standalone backends, not automatic Manager acceptance.
- Typed evidence frontier and source-bound snapshots: preserve unavailable, partial, stale and observed distinctions. No whole X-Ray scan on Manager refresh, no raw hardware access or privilege expansion, no dependency on X-Ray being installed, and no copying unqualified donor capabilities into a live measurement.

X-Ray does not replace Manager's process/service/cgroup effect authority, runtime histories, or independent readbacks. SMART/quotas, GPU/network workload policy, complete crash history and startup impact still require their own native implementation/proofs; the donor assessment does not close those gates. Further shared provider design remains a proposal, not an adopted runtime architecture.
