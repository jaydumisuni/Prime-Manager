# Manager delivery boundary

Authority: current functional ROADMAP.md §§5, 25, 107–110; Patrol routing and existing Builder.

Manager owns the standalone application, native host providers, common UI/models, Prime adapter, fixtures and compatibility records. Native host functionality is part of Manager, not a competing Prime Core. Prime OS owns generation and optional component admission only for Prime integration. Do not patch Prime OS to make standalone Manager work.

Builder is the only build/packaging execution owner. Read-only Builder plan on KRATOS returned schemaVersion 3, identified the current Python proof scripts as the primary root and offered unconfigured AppImage/DEB/RPM targets. Those are not Manager application artifacts. That planning receipt predates the native GTK/WebKit entry point. Recover a fresh Builder plan for the real application, qualify the native backend and runtime, then use the selected supported standalone delivery target. If its detection lacks a required capability, correct the shared Builder through its existing project workflow, not a second build engine.

PM0 deliverable: exact Manager-facing functional source and fixture proof, a source-owner/compatibility matrix and explicit unavailable dependencies. PM1 completes the actual application and Manager-owned native Linux backend. First standalone production artifact requires PM1/PM1.5 proofs and Builder delivery on a supported ordinary PC. PM2 completes deep native control; other OS providers have separate compatibility proofs. Prime component delivery is independent and later integrates the same complete application. No installer, runtime package or Prime OS deployment is claimed by PM0.
