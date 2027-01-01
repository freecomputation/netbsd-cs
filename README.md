# NetBSD-CS

<p align="center">
  <img src="docs/assets/netbsd-cs-logo.png" alt="NetBSD-CS project logo" width="480" />
</p>

**A workstation for the study of computation itself.**

NetBSD-CS is an independent Free Computation project based on NetBSD 11.1 amd64. A single BIOS installer brings together the base system, a native desktop, a programming laboratory, an offline library and the sources for rebuilding the distribution.

**Development preview.** This branch builds a local candidate. No stable image has been published. The Libreboot X200 still needs a physical trial. The previous T420 community report covers an earlier development installation. For an upstream installer, see the [official NetBSD images and checksums](https://cdn.netbsd.org/pub/NetBSD/images/11.1/).

| I want to… | Start here |
|---|---|
| Study offline | [Reading Room](research/library.html) · [22 experiments](research/README.md) · [six-week guide](research/experiments.md) |
| Choose software | [Profiles, tools and advisories](docs/software.md) · [local books](docs/books.txt) · [project sources](docs/projects.txt) |
| Rebuild a candidate | [From the installer](docs/rebuild.md) · [Native build and preservation](docs/integrated.md) · [image design](docs/image.md) |
| Test an installation | [Installation and recovery](docs/install.md) · [Libreboot X200](docs/libreboot.md) |
| Use the desktop | [Chalk](docs/chalk.md) · [desktop settings](docs/desktop.md) · [networking](docs/network.md) |
| Maintain an installation | [Security and updates](docs/updates.md) · [release checklist](docs/releases.md) |

## First session

Use your ordinary account. Try these commands without a network connection.

```sh
csupdate status
csupdate doctor
csupdate security
csupdate read
csupdate lab --list
csupdate lab paths machine frames
csupdate lab
```

`csupdate read` opens the terminal library. Choose a number or use `csupdate read guide` to open a title directly. Press `q` to return. `csupdate books` and `csupdate projects` locate the offline collection. The same tour is in `~/START-HERE.txt`.

The initial foundation includes 20 runnable experiments. The workstation profile adds Python bisection and PARI/GP. It also extends the checkpoint experiment with an independent replay and five Coq proofs of the continuity model. `csupdate lab --all` requires every experiment. To edit a program, copy it to your own workspace first.

```sh
src=$(csupdate resources)
cd ~/computation/algorithms
cp -i "$src/algorithms/paths.c" .
cc -std=c99 -Wall -Wextra paths.c -o paths
./paths
```

## Installation media

If you already have a trusted copy of the installer, [recover the pinned cache and source directly from it](docs/rebuild.md). The recovery path needs the expected commit and original raw image digest from a separate trusted record. An optional test procedure can rebuild from a disconnected foundation installation without adding system packages.

For an initial build, use an ordinary account on NetBSD 11.1 amd64. With a complete verified input cache and the four pinned local component builds, use a clean checkout and a fresh output directory outside it.

```sh
python3.13 -B build/native/workstation.py build ../cache ../candidate
(cd ../candidate && cksum -a SHA256 -c SHA256)
```

The result is a 7 GiB raw BIOS image. Use the [full build instructions](docs/integrated.md) for initial acquisition, trusted inputs, component compilation and a second independent build. Keep artifacts and the preservation copy private during review. The older cross-build workflow produces a different image.

**Test on a blank virtual disk first.** The installer is for a fresh installation. It can erase the destination after confirmation. Choose Full installation, set the root password and add an ordinary user. The default is outside `wheel`. Power off, remove the installation medium, then boot the new disk. Use the local root console for administration. The [hardware guide](docs/install.md) covers recovery and physical qualification.

## Software and security

The image contains 792 distinct package archives across eight overlapping profiles, plus the NetBSD sets, source archives, project kits and books. The 46-package foundation and the languages and extended profiles cover 300 distinct packages with no matches in the signed advisory snapshot dated 24 December 2026. Other profiles have [known matches](docs/software.md). The package archive lock records exact bytes. Review package provenance, current advisories and redistribution terms before use or publication.

```sh
csupdate offline
csupdate offline show languages
csupdate offline verify
```

After review, the local administrator can run `csupdate offline install languages` or `csupdate offline install extended`. An installation with advisory matches stops for review. Keep the base system and packages current separately. Use `csupdate security` as root for a full local check and `csupdate audit` once deliberately connected. Read the [maintenance guide](docs/updates.md) before changing repositories or updating project code.

The image starts with remote login and automatic networking disabled. GENERIC remains the default kernel. The MT7921U test kernels, Linux Communicator guest setup and the NetBSD Codex port are optional. The CLI lacks a native command sandbox. Use a disposable isolated account for testing. The installer never supplies login credentials or grants consent to a service.

## Desktop

On a graphics console, `startx` opens xterm and twm with the foundation profile. The workstation profile adds stock Window Maker. Run `csupdate launch reading-room` for the library, `csupdate terminal` for Ledger, or `csupdate chalk help` for the optional private Chalk build. Review the desktop profile separately for browsers, a file manager and additional viewers. Preserve your existing session files when testing.

## Development

Run `sh tests/check.sh` with Git, Python 3.12 or 3.13, a C compiler, Bash and the X11, Cairo and Pango development files. The host suite covers scripts, lab output, deliberately incorrect results, archive safety, disk geometry, library links, package profile selection and recovery of an offline checkout. Validate a real installation separately using the [guest test procedure](docs/install.md).

For an existing NetBSD 11.1 installation, `sh install.sh --plan` shows the Git provisioning plan. That route requires a separately reviewed administrative checkout and a matching package repository. It does not recreate the offline collection. New installations should use the native image once qualified.

## Licensing

See [LICENSE](LICENSE) for original project code. Third-party materials retain their own terms. The [Chalk changes](config/chalk/NOTICE) use GPL-2.0-or-later. Keep the book credits, NetBSD notices, package licenses, firmware terms and corresponding sources with any permitted distribution. See the [release review](docs/releases.md) before sharing an image.
