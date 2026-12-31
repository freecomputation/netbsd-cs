# Build and preserve the native installer

Use an ordinary account on **NetBSD 11.1 amd64** with the compiler and X11 sets, Git, Python 3.13, the base package tools and `gpgv` on `PATH`. The base provides makefs, installboot, fdisk, disklabel, cksum and the compiler. Use a clean complete Git clone. Work on a local filesystem with room for large files. Budget at least 40 GiB for the input cache, preservation copy and two image builds, with additional space for compilers and VM tests. Prefer simple absolute paths without spaces. Keep the checkout, inputs and outputs separate.

The fastest repeat build starts with a trusted preservation copy. The initial acquisition instructions below are for recreating that copy. A new candidate needs an independent [installation test](install.md).

## Rebuild without downloading anything

Given an intact `seed` directory, compare its manifest with a digest obtained separately from a trusted source. Review `seed/rebuild.sh` before running it. In the directory containing `seed`, use a fresh destination.

```sh
(cd seed && cksum -a SHA256 -c SHA256)
sh seed/rebuild.sh "$PWD/repeat"
(cd repeat/image && cksum -a SHA256 -c SHA256)
```

The script verifies the saved files, clones the local Git bundle and builds `repeat/image/netbsd-cs.img`. It reuses the four verified component outputs. Rebuilding those components from source is a separate test. Keep the builder tools available locally. The seed is a build input collection and contains third-party software. Review rights before moving it to another machine.

## Acquire the inputs once

From a reviewed NetBSD-CS checkout, record `git rev-parse HEAD` and confirm that `git status --porcelain` prints nothing. The commands use sibling directories outside the checkout. Set `base` again if you change shells.

```sh
base=$(cd .. && pwd -P)
cache=$base/cache
umask 077
python3.13 -B build/native/fetch.py "$cache"
```

Only the acquisition step and initial preparation of the Codex port need access to upstream sources. The fetcher reuses previously verified files and rejects drift. It checks the two OpenPGP signatures and the signed release hashes, resolves the pinned 11.0_2026Q4 x86_64 packages for this 11.1 system and checks the complete package lock. The database, mirror index and package URLs can change or disappear. If a hash differs, use a preserved copy or review a new snapshot in a separate revision. Never replace pins just to get a successful build.

Verify these primary identities independently against the [NetBSD security team](https://www.netbsd.org/support/security/) before treating a build as trusted.

| Use | Fingerprint accepted by this revision |
|---|---|
| Release hash list | `271133262BF35CB50D4F504689261E17F5EF49FF` |
| pkgsrc advisory database | `B8DD404FC682CF473AEEE227CD605D62E1EC970A` |

See [inputs.py](../build/native/inputs.py), [registry.py](../build/native/registry.py), [revisions.txt](../build/native/revisions.txt) and [components.txt](../build/native/components.txt). Release signatures authenticate the NetBSD sets. The separate project package lock pins particular archive bytes. Neither a local Git ID nor the package lock independently proves the publisher's identity.

## Rebuild local components

Run these steps once for a new cache, sequentially on a memory-constrained host. Each output directory must be new. The builder compares each result with `components.txt` before it reports success. It does not replace the running kernel or install packages on the host.

```sh
python3.13 -B build/native/rebuild-tools.py theseus "$cache" "$base/worker"
JOBS=2 python3.13 -B build/native/rebuild-tools.py kernels "$cache" "$base/wifi"
```

The worker uses a private Go 1.26 toolchain extracted from its pinned package, runs the tests, vet and two interruption trials and builds with trimmed paths. The Wi-Fi build uses the pinned syssrc, both kernel configurations and the firmware checks. `GENERIC` remains the boot default.

The optional CLI is required to reproduce this specific image. Use the pinned [NetBSD port](https://github.com/freecomputation/codex-netbsd), a clean revision and an independently prepared `work` tree. Its build additionally needs the port's Rust, Clang, bindgen, protobuf, CMake and other host prerequisites. Run the port's host check first. To prepare a new port tree from the network, start in the NetBSD-CS checkout.

```sh
port=$base/codex-netbsd
rev=$(awk '$1=="codex-netbsd" {print $2}' build/native/revisions.txt)
git clone --no-checkout https://github.com/freecomputation/codex-netbsd.git "$port"
git -C "$port" checkout --detach "$rev"
(cd "$port" && sh tools/check-host.sh && python3.13 tools/prepare.py work)
```

For a completely offline compiler repeat, preserve a Git bundle of the port and the prepared `work/upstream`, `work/crates`, `work/vendor`, `work/upstream.toml`, `work/netbsd.patch` and `work/tokio-netbsd.patch` separately with checksums. Restore those in a clean port checkout without a previous target directory. Neither the general build seed nor the installer includes the entire Rust dependency tree. Keep credentials, Cargo home and user settings out of the source copy.

```sh
JOBS=1 python3.13 -B build/native/rebuild-tools.py codex "$cache" "$base/cli" --port "$port"
cp "$base/worker/out/theseus-ccm" "$cache/tools/"
cp "$base/wifi/out/netbsd.mt7921u" "$base/wifi/out/netbsd.mt7921u-probe" "$cache/tools/"
cp "$base/cli/out/codex-media.tar.gz" "$cache/tools/"
```

Use a new cache for a different selection. Retain earlier verified outputs until the new ones have been compared.

## Assemble, freeze and compare

```sh
python3.13 -B build/native/workstation.py verify "$cache" "$base/verified"
python3.13 -B build/native/workstation.py build "$cache" "$base/first"
python3.13 -B build/native/workstation.py freeze "$cache" "$base/seed"
sh "$base/seed/rebuild.sh" "$base/second"
cmp "$base/first/netbsd-cs.img" "$base/second/image/netbsd-cs.img"
(cd "$base/first" && cksum -a SHA256 -c SHA256)
```

`verify` checks the input set without making a disk. `build` stages the source, compiled installer, offline catalog and boot files, then checks the disk geometry. `freeze` writes an independent copy of only the allowlisted inputs, a source bundle and a manifest. Preserve the seed manifest's digest separately. Keep the source tree and cache unchanged while a build is running.

For local compression use `gzip -n -6 -c netbsd-cs.img > netbsd-cs.img.gz` in a new artifact directory containing the raw file. Compare the decompressed stream with the original, retain hashes for both and record the exact Git revision, host, tool versions and test record. A matching pair of builds is only one [release check](releases.md).
