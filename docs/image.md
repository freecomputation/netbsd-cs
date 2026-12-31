# Native image design

NetBSD-CS targets NetBSD 11.1 amd64 with BIOS boot. The installer medium uses an active NetBSD MBR partition starting at sector 63. The partition boot record, disklabel and FFSv1 filesystem share the same geometry. The target installation uses the native NetBSD bootloader. GPT on a BIOS-booted target is a separate choice from the installer medium's partition layout.

## Build stages

1. `build/native/fetch.py` is the explicit network step. It pins the 11.1 release and source sets, signed hash list, signing keys, signed advisory snapshot, quarterly package index, project archives and books. The offline builder never calls this downloader.
2. `inputs.py` requires the expected signing fingerprints, verifies release hashes and compares all package archive hashes with the pinned aggregate lock before examining package metadata. `registry.py` resolves exact packages on NetBSD, checks version constraints and conflicts and records license identifiers. The quarterly pkgsrc archives are locked by project hashes. The NetBSD release signature does not cover them.
3. `installer.py` compiles the release sysinst sources and applies the fresh-install changes at checked source locations. Source drift is fatal. The built-in English catalog matches this menu. The installed system retains its language files.
4. `catalog.py` exports a clean Git revision, the books, projects, NetBSD sources and package profiles. A sorted tar archive assigns fixed owners, modes and timestamps. The build includes explicitly named components. No local home directory or machine configuration is copied.
5. `media.py` stages an installer with a locked root account. `disk.py` creates a regular file with `makefs`, writes the bootstrap using file offsets and validates the MBR, partition record and disklabel. No host disk or kernel installation is involved.
6. `startup.sh` uses temporary writable directories and checks the installation files before disk selection. `target.sh` checks the mounted destination and available space. `bootstrap.sh` runs inside that fresh target, locks the factory empty password, checks the package set and deploys the foundation. The installer requires valid credentials for root and an everyday user before reporting success.

## What a checksum means

The build fixes the epoch to Unix time 1796083200. The build host, tool versions, Git revision, input bytes and package selection remain part of the reproduction conditions. Compare two independent image files with `cmp`. A successful rebuild says nothing about whether a mutable online repository still contains the same inputs. Keep a [preservation copy](integrated.md).

An embedded checksum catches damage. A trusted, separately authenticated image digest is needed before booting media obtained from someone else. BIOS boot does not authenticate the loader. Installed filesystems must have independent entropy, credentials and identities. Compare installed versions, package names and lab outcomes when testing two installations.

## Earlier builders

The original Linux cross-builder, offline tar prototype and Git installers are retained for development history and specific tests. Their artifacts have different contents and assumptions. This candidate uses the native path in `build/native` exclusively. The upstream NetBSD [installation media guide](https://www.netbsd.org/docs/guide/en/chap-inst-media.html) describes the base platform.
