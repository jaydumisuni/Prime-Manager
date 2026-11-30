# Prime Manager standalone Linux runtime

The standalone runtime package is produced by THETECHGUY Builder using the
existing runtime-package target. It does not require Prime OS or Prime Core.

Requirements: Linux with procfs/sysfs, Python 3, GTK 3 and WebKitGTK 4.1
introspection, Node.js, and systemd for service controls. Resource controls
depend on the controllers available to the selected native unit. No bundled
OS libraries, privilege escalation or automatic dependency installation.

Portable installation: extract the Builder archive into a dedicated directory
and run ./prime-manager from that directory. The app defaults to the Linux
backend. Select the separate Prime adapter with --backend prime. The package
is a portable runtime distribution, not a distribution-managed .deb installer.

The native OS remains the source of truth. Optional unsupported controls are
reported as unavailable; scheduling controls apply to the selected leader
thread; captured-tree termination is not an atomic process-containment action.
