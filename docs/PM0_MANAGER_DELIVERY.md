# Manager delivery boundary

Authority: current functional ROADMAP.md §§5, 25, 107–110; Patrol routing and existing Builder.

Manager owns its application source, UI, pure client-side models/adapters, fixtures and version compatibility records. Prime OS owns generation and optional component admission. Missing platform capabilities remain unavailable; do not patch Prime OS or embed a replacement collector in a Manager package.

Builder is the only build/packaging execution owner. Read-only Builder plan on KRATOS returned schemaVersion 3, identified the current Python proof scripts as the primary root and offered unconfigured AppImage/DEB/RPM targets. Those are not Manager application artifacts. Do not build/package any of them from this pre-PM1 workspace. Manager's actual entry point and selected runtime must be established first; then ask Builder to detect the real application root and select the supported delivery target. If its detection lacks a required capability, correct the shared Builder through its existing project workflow, not a second build engine.

PM0 deliverable: exact Manager-facing functional source and fixture proof, a source-owner/compatibility matrix and explicit unavailable dependencies. PM1 builds the actual application and connects supplied platform interfaces. First production artifact additionally requires the PM1/PM1.5 proofs and delivery through an eligible Prime generation/component path. No installer, runtime package or Prime OS deployment is claimed by PM0.
