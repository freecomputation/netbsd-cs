# Image engineering

Target release: NetBSD 11.1 amd64 (November 2, 2026). Preserve a BIOS boot path for SeaBIOS.

## Milestones

- [x] Initial repository and workstation profile.
- [ ] Pin and authenticate upstream release/source inputs and pkgsrc package snapshot.
- [ ] Resolve every selected package and dependency against the target ABI; record versions, licenses and SHA-256 checksums.
- [ ] Construct an offline package repository and embed it, configuration and provisioning in installation media. Prefer stock sysinst with an explicit workstation setup step; investigate NetBSD embedded mkimage for a separate preinstalled live image.
- [ ] Validate an installation without network access; never use an automatic destructive installer.
- [ ] Test BIOS boot and installation to a blank virtual disk with QEMU. Check ordinary user creation, X11, compilers, package database and example programs.
- [ ] Test on physical X200 including WLAN and suspend.
- [ ] Publish checksummed artifacts, license notices, software manifest and known limitations.

The integrated path is documented in [integrated.md](integrated.md). A source-level sysinst hook and build wrapper now exist; this is still unvalidated. Do not mark the offline milestone complete until the image has passed a disconnected installation.

The wrapper in build/upstream-media.sh is a starting point for stock media only. Run it on a supported build host with an authenticated, explicitly chosen NetBSD source tree; do not mistake its output for the customized product.

Upstream reference: https://netbsd.org/docs/guide/en/chap-inst-media.html
