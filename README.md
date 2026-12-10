# NetBSD-CS

A workstation for the study of computation itself. An independent Free Computation project based on upstream NetBSD, initially targeting the Libreboot ThinkPad X200 (amd64, SeaBIOS).

**Status: development foundation; no validated custom installation image yet.**

## Principles

* Keep the upstream kernel, installer and base system intact wherever practical.
* Prefer small, transparent, keyboard-driven tools and local documentation.
* Organize work around algorithms, systems, languages, mathematics, networks and formal methods.
* No automatic disk erasure, embedded passwords, remote services or telemetry added by this project.
* Distinguish verified packages from candidates and record exact build inputs before release.

## Getting started (development)

Install upstream NetBSD 11.1 amd64 using the BIOS USB image and select the compiler and X11 sets. Create a normal user. See [installation notes](docs/install.md).

After copying this repository to the installed machine, inspect the manifest and run:

    sh scripts/provision.sh --plan
    su -m root -c 'sh scripts/provision.sh --apply'

Then as your normal user:

    sh scripts/workspace.sh

This is the interim provisioning route, not a preconfigured installer. The apply command requires networking and an available binary package repository. No package installation is forced by default.

## Libreboot compatibility

Read [the X200 boot contract](docs/libreboot.md). We retain the firmware GRUB menu and target its SeaBIOS handoff, not direct BSD kernel boot from bare-metal GRUB. See [offline bundle prototype](docs/offline.md) for package preparation.

## Integrated installation (development)

The [integrated image builder](docs/integrated.md) is the intended release path. It embeds the offline package closure into the BIOS installer and runs workstation setup within sysinst before installation completion. The ordinary provisioning commands above are developer fallbacks only, not the supported final experience. No final image has passed validation yet.

## Image work

[Build design](docs/image.md) describes the planned offline media. The upstream build wrapper generates **stock** media from a supplied NetBSD source checkout; it does not yet embed the workstation.

## License

Original project code: BSD-2-Clause (see LICENSE). Upstream NetBSD, pkgsrc and third-party components retain their respective licenses and notices. No affiliation with the NetBSD Foundation is implied.
