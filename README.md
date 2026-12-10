# NetBSD-CS

<p align="center">
  <img src="docs/assets/netbsd-cs-logo.png" alt="NetBSD-CS project logo" width="480" />
</p>

A workstation for the study of computation itself. An independent Free Computation project based on upstream NetBSD, initially targeting the Libreboot ThinkPad X200 (amd64, SeaBIOS).

**Status: development foundation; no validated custom installation image yet.**

## Principles

* Keep the upstream kernel, installer and base system intact wherever practical.
* Prefer small, transparent, keyboard-driven tools and local documentation.
* Organize work around algorithms, systems, languages, mathematics, networks and formal methods.
* No automatic disk erasure, embedded passwords, remote services or telemetry added by this project.
* Distinguish verified packages from candidates and record exact build inputs before release.

## Install from Git (development)

On NetBSD 11.1 amd64 with compiler and X11 sets, Git and network access:

    git clone https://github.com/freecomputation/netbsd-cs.git
    cd netbsd-cs
    sh install.sh --plan

Review the checkout, then as root in the same directory run:

    sh install.sh --apply

As your normal user:

    /usr/local/bin/csupdate init
    /usr/local/bin/csupdate check

See [installation and updates](docs/updates.md) for explicit commit approval, optional SSH signature verification, package updates, audits, rollback limits and base-system upgrade instructions. This also works as the intended bootstrap for candidate images built before csupdate existed. NetBSD runtime validation remains pending.

## Scientific workstation preview

After updating, as your ordinary user run `csupdate desktop apply` to opt into
the Chalk theme and application menu (backs up existing Window Maker settings).
Run `csupdate doctor` and `csupdate lab` to validate tools and examples.
The offline handbook and laboratory catalogue are under `csupdate resources`.
Dillo and Lynx are optional script-free browsers; as root run
`csupdate browser dillo` or `csupdate browser lynx`. Neither is required
for deployment. Optional Firefox provides a separate JavaScript-capable path for
university sites, communication and ChatGPT. Xfce Terminal and wpa_gui are
optional native desktop additions; install using `csupdate terminal` and
`csupdate network install` as root. See [network setup](docs/network.md).
The core desktop remains independent of JavaScript.
The desktop remains Window Maker, with a native optional taskbar, file manager,
keyboard resize controls and reversible settings. See [desktop conventions](docs/desktop.md).
For convenient updates use `csupdate upgrade` as root and review the displayed revision.
This workstation preview awaits physical runtime verification.

Chalk is now a maintained source-level Window Maker derivative in development.
See [Chalk architecture and source preparation](docs/chalk.md). The patched
window manager is not yet a supported replacement for the installed binary.

## Libreboot compatibility

Read [the X200 boot contract](docs/libreboot.md). We retain the firmware GRUB menu and target its SeaBIOS handoff, not direct BSD kernel boot from bare-metal GRUB. See [offline bundle prototype](docs/offline.md) for package preparation.

## Integrated installation (development)

The [integrated image builder](docs/integrated.md) is the intended release path. It embeds the offline package closure into the BIOS installer and runs workstation setup within sysinst before installation completion. The ordinary provisioning commands above are developer fallbacks only, not the supported final experience. No final image has passed validation yet.

## Image work

[Build design](docs/image.md) describes the planned offline media. The upstream build wrapper generates **stock** media from a supplied NetBSD source checkout; it does not yet embed the workstation.

## License

Original project code: BSD-2-Clause (see LICENSE). Upstream NetBSD, pkgsrc and third-party components retain their respective licenses and notices. No affiliation with the NetBSD Foundation is implied.
