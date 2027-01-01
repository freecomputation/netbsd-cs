# Rebuild from the installation medium

A trusted copy of the native NetBSD-CS installer can supply all the project inputs for a second 7 GiB raw image. No downloads, administrator login, package installation or access to a real disk device are needed during the build. Allow 20 GiB of free space in your home filesystem. Work as an ordinary user on NetBSD 11.1 amd64. Keep the machine disconnected while testing the candidate.

## Before using the medium

Obtain the full 40-character NetBSD-CS Git revision and the SHA-256 of the **uncompressed raw file** from an independent, trusted record. Verify the original raw file with `cksum -a SHA256 netbsd-cs.img` before booting it or using any code from it. An embedded checksum list only detects damage. The local development image has no public release signature.

Ask the system operator to make the verified installer available read-only, for example at `/mnt`. Check the mount and keep it unchanged. Use a new destination under a private directory with a simple path. In the commands below set `rev` and `sha` to the two independently recorded lowercase hex values. Keep a separate copy of both values.

## With maintained build tools

Use a full NetBSD installation including the compiler, X11 sets, base package tools, Python 3.13, Git in `/usr/pkg/bin` or `/usr/bin` and a trusted `gpgv`. Use a clean shell and tool path. You can run the following directly on a suitable development system.

```sh
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin LC_ALL=C TZ=UTC
work=$HOME/repeat
python3.13 -I -B /mnt/amd64/rebuild/recover.py /mnt "$work" "$rev"
python3.13 -B "$work/source/build/native/workstation.py" build "$work/cache" "$work/image"
file=$work/image/netbsd-cs.img
cksum -a SHA256 "$file"
test "$(cksum -q -a SHA256 "$file")" = "$sha"
```

If you retained the original raw file, also run `cmp netbsd-cs.img "$file"`. Investigate any mismatch before using the rebuilt image. The build checks the release and advisory signatures, the input pins, the package selection and each archive. Recovery alone does not perform those authentication steps.

## With only the installed foundation

This optional path uses the original, matching NetBSD-CS foundation installation. The installed catalog must still pass `csupdate offline verify`. The script reads six locked packages from it and extracts a private Python interpreter, standard library, signature verifier and four libraries. No system packages are added. Git is already in the foundation.

The December 2026 database reports **three matches for the Python package and two for the GnuPG package**. They apply at package granularity. A match does not by itself establish whether this particular use is affected. Prefer maintained external tools. For a disconnected, disposable reproduction test, inspect the five matches before deciding. This first command prints the review and exits unsuccessfully before extraction.

```sh
repeat=/usr/local/share/netbsd-cs/offline/dist/build/native/repeat.sh
sh "$repeat" /mnt "$HOME/repeat" "$rev" "$sha"
```

Only if you accept those risks in that test environment, repeat with `--accept-advisories` as the last argument. The script verifies the catalog and package hashes, requires the signed audit to agree with the preview, rebuilds the image and compares its SHA-256 with `sha`. A signature or hash error still stops the process. It removes the temporary tools on normal exit. The recovered source and cache remain in `$HOME/repeat/inputs`, and the raw image is `$HOME/repeat/image/netbsd-cs.img`. Use a new directory for another attempt.

## What is preserved

The installer carries the original book archives, four unpacked projects' original archives, the NetBSD set index, this distribution's Git commit object, the revision and [recovery script](../build/native/recover.py) in `amd64/rebuild`. The remaining inputs come from the NetBSD binary sets and `amd64/offline.tar`. Files are selected explicitly. The builder does not save a user's Git configuration, working tree changes or home directory.

The restored source is a clean, single-commit shallow checkout without remotes. Recovery checks the Git tree and commit IDs, including executable bits. For full history and an independent backup, retain the [separate seed](integrated.md) from a complete checkout. Both paths reuse the four pinned component outputs. Rebuilding the kernels, worker and optional CLI from their own sources is a separate exercise. The full Rust vendor tree and a rebuild of every upstream package are outside the raw-image reproduction test.
