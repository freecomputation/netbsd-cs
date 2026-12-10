# Chalk: a native desktop derivative

Chalk is a source-level derivative of GNU Window Maker, pinned to upstream
0.96.0 (commit d0aa2cefcdd3ea72fa463213314757647cde46b3).
Its patch series is maintained in config/chalk; upstream remains attributable.
Window Maker derivative code is GPL-2.0-or-later. The independent NetBSD-CS
utilities remain BSD-2-Clause unless otherwise noted.

## First source revision

* Actual frame geometry: 14 px resize strip, 40 px corner targets.
* Plain double-click on an unshaded resizable titlebar maximizes or restores.
* In Alt+F8 mode, R selects persistent resizing; M selects moving.
  Arrow keys operate without a held modifier; Return accepts, Escape cancels.
  Existing Ctrl override remains available.
* Defaults: 350 ms double-click interval, 26 px title bar, snapping enabled,
  animations disabled, and standard close/maximize/move-resize bindings.
  Existing user preferences may override defaults.

## Test procedure

csupdate chalk source prepares a patched source checkout, not a binary install.
CI checks that the patch applies to the pinned source and attempts to compile
it on Linux. An experimental native NetBSD build is also available:

    csupdate chalk build

Run it as an ordinary user, not root. It checks for the compiler, Git, GNU make,
Autoconf, Automake, libtoolize, pkg-config, gettext and makeinfo, and needs
the NetBSD X11 development sets. Additional libraries may be reported by
configure. Use pkgin search to locate missing tools and install only reviewed
packages from your configured repository. No packages are installed by the
build command itself.

Every attempt creates a new private directory beneath
~/computation/operating-systems/chalk-builds. The pinned upstream is cloned
and patched afresh, compiled with two jobs, and installed into that attempt's
install directory. Build output is retained in build.log; a BUILT marker
appears only after the private binary passes its version check. The command
never modifies the existing source checkout, system Window Maker or login
configuration. A failed build can be inspected without affecting the desktop.

Native compilation, pkgsrc integration and nested X11 runtime tests remain
separate validation gates; a successful version check is not a desktop test. Do not replace the running wmaker binary on the T420.
The current menu and desktop controls remain the supported fallback.
Graphics corruption still requires csupdate graphics and hardware testing.

## Architectural conventions

Chalk owns interaction semantics and visual language: conventional pointer and
keyboard controls, readable decoration, predictable window focus, stable
session startup, a native application and task switcher, system status and
settings, and integration with csupdate. Future first-party UI code should
use C and Xlib/WINGs where practical, with explicit IPC and no browser engine.
Third-party scientific tools, browsers and file formats remain interoperable
applications, not the identity of the desktop.

The earlier tint2/PCManFM optional integration is transitional, not the final
architecture. Do not make those packages mandatory or build a distribution
around a different desktop environment. Replace them only with tested
first-party equivalents. Avoid an in-place fork of pkgsrc libraries until
packaging can coexist with upstream Window Maker.

Release gates: clean build on NetBSD amd64; nested X11 login and exit; move,
resize, maximize and cancel; focus across multiple clients; multiple workspaces;
recovery with stock Window Maker; no regressions on Intel X200/T420.
