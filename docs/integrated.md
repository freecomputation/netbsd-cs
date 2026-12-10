# Integrated BIOS installation

The release contract is a single self-contained USB image, not an online post-install bootstrap. The user selects the destination disk, full installation with X11, and account credentials in sysinst. Before normal boot, the installer installs the local package closure and initializes the workstation. No firmware changes are made.

## Build (maintainers only)

On a supported NetBSD build host or supported cross-build host with Python 3, obtain an authenticated NetBSD 11.1 source checkout and the validated offline bundle generated in a clean NetBSD 11.1 amd64 VM. Use a dedicated disposable checkout; the builder modifies its sysinst source. Ensure the selected source revision and binary package ABI match.

    sh build/integrated-media.sh /absolute/netbsd-src /absolute/bundle /absolute/new-output

The wrapper invokes upstream build.sh to build tools and release sets, copies a verified bundle archive into the release directory and then builds the BIOS installation image using upstream bootimage tooling. It uses an 8192 MiB image by default; choose a larger IMAGE_MB for larger bundles. Budget at least 16 GB of USB capacity. Record upstream commit, package closure, checksums, and third-party notices before any public release.

During installation the hook runs after extraction and before account setup, allowing the new user to inherit the workstation skeleton. The hook must succeed before the normal installation-complete message. Failure is not a successful installation. The hook only affects fresh installation; upgrades are not supported by this prototype.

## Release tests (all mandatory)

* Offline VM installation with full sets, no virtual network adapter.
* Remove media, boot the installed disk, log in as newly created ordinary user.
* Test compiler, Emacs, Window Maker, Python, mathematics, workspace and package DB.
* Repeat installation from scratch and compare installed package manifests.
* Verify no default credentials, no unsolicited network services, no automatic disk selection.
* Physical Libreboot X200: existing GRUB menu to SeaBIOS, USB and installed disk boot, graphics, networking, battery, suspend and TrackPoint.

The builder and hook are untested on NetBSD at this stage. Host tests only validate the patch shape and shell syntax. Do not distribute as a stable release until these gates are passed.
