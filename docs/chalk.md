# Chalk: a native desktop derivative

Chalk is a source-level derivative of GNU Window Maker, pinned to upstream
0.96.0 (commit d0aa2cefcdd3ea72fa463213314757647cde46b3).
Its patch series is maintained in config/chalk; upstream remains attributable.
Window Maker derivative code is GPL-2.0-or-later. The independent NetBSD-CS
utilities remain BSD-2-Clause unless otherwise noted.

## Window controls

* Windows+Space opens the application menu. Run `csupdate controls apply` to
  apply the binding to existing Window Maker preferences.
* The dash button minimizes. The square next to Close maximizes or restores a
  resizable window. The square uses overlapping outlines while maximized.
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
CI checks that the patches apply to the pinned source, builds the derivative on
Linux, and exercises the menu shortcut and window buttons under Xvfb. An experimental native NetBSD build is also available:

    csupdate chalk build

Run it as an ordinary user, not root. It checks for the compiler, Git, GNU make,
Autoconf, Automake, libtoolize, pkg-config, gettext and makeinfo, and needs
the NetBSD X11 development sets and the pkgsrc Pango libraries. Additional libraries may be reported by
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

## Experimental live session

A native build and version check have passed on the development T420.
A nested server is optional for manual testing. Save your work before logout.
As your ordinary user, run:

    csupdate desktop apply
    csupdate chalk enable
    csupdate chalk status

Enable selects the newest completed private build, or accepts its explicit
directory name (build.XXXXXXXX). It replaces only the standard final Window
Maker exec line in existing .xinitrc and .xsession files, keeping original
copies in ~/.netbsd-cs-chalk. Missing session files are created from the
standard configuration; custom session files are refused rather than replaced.
The existing desktop is not stopped. Log out and back in (or run startx from
the console) to test Chalk. Stock Window Maker remains installed. Both use the
same Window Maker user preferences; back up personal settings before testing.

To return to stock, run csupdate chalk disable as the ordinary user and log
out and back in. The session wrapper is independent of the installed project
revision. If graphical login fails, switch to a text console, log in and run
the disable command, or remove ~/.netbsd-cs-chalk/selected to select stock
without depending on csupdate. Original session backups are retained.
A missing Chalk binary or a nonzero exit falls back to stock Window Maker.
A hung window manager still requires logging out or switching to a console.

Native graphical runtime and pkgsrc integration remain unverified; a
successful version check is not a desktop test.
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

Release gates: clean build on NetBSD amd64; graphical login and exit (nested or direct); move,
resize, maximize and cancel; focus across multiple clients; multiple workspaces;
recovery with stock Window Maker; no regressions on Intel X200/T420.

## Chalk 0.1 desktop components

Run `csupdate chalk ui` as your ordinary user to compile the panel, searchable
launcher and settings into `~/.netbsd-cs-chalk/ui`. The components use X11 for
windows and Pango with Cairo for text. Window titles use UTF-8 and fall back
through the installed fonts for other scripts and emoji.
The panel starts on the next Chalk login after re-running csupdate chalk enable
(which refreshes the saved session wrapper). Start it manually via csupdate panel
for a live test. Remove ~/.netbsd-cs-chalk/ui-enabled to disable autostart.
The panel uses EWMH client lists and activation messages, includes an interface-up indicator (not an internet connectivity test), clock and
load average, and reserves screen space on compatible window managers.
The launcher searches the local application catalog by name, command ID,
category or description. Searches can combine words, such as `research offline`
or `mathematics algebra`. Settings use the same interface and open the existing
tools. Battery status, full configuration editing, multihead layout and
replacing WPrefs remain future work.

Ledger is the NetBSD-CS terminal front end, using the native XTerm engine and
Bash for reliable terminal behavior, history and command completion. It is not
yet an independent terminal emulator. The workstation includes Bash and
bash-completion. On an older installation, run `csupdate terminal` as root. Press Tab to complete
commands, paths, `csupdate` subcommands and lab IDs. The completion
package adds command-specific suggestions for tools such as Git. Ledger uses
UTF-8 XTerm. Color and joined emoji display depends on XTerm's renderer.
History is saved to ~/.netbsd-cs-ledger/history with private permissions. Use Up,
Down and Ctrl+R. Commands prefixed by a space are excluded by default;
never enter credentials as command arguments. Existing shell settings are not
rewritten. The rescue XTerm remains available. No shell history is retroactively
reconstructed. The new Chalk branding appears after csupdate chalk build and
csupdate chalk enable, followed by logout/login. csupdate chalk appearance
applies decoration colors without modifying the wallpaper.

Use csupdate desktop menu for a menu-only refresh that leaves the wallpaper
and decorations unchanged. It retains the previous menu in
~/GNUstep/Defaults/WMRootMenu.before-chalk if a menu already exists.

Use the mouse wheel, arrows, Page Up/Down or Home/End to move through results.
Press Enter to open the selected result, Ctrl+U to clear the search, and Escape
to close the launcher. The scrollbar and result range show where you are in
long lists. The panel excludes desktop windows, docks and clients that request
exclusion from taskbars. Existing users can run `csupdate chalk ui` again to
rebuild the launcher after updating the project.
