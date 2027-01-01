# Back up and restore the workstation projects

Use the [recovery checkout and prerequisites](README.md). Keep an independent record of the trusted recovery commit and manifest hashes. Use a private destination outside Git. A second copy on the same disk helps with accidental edits but still shares the risk of disk failure.

## Preserve public Git history

```sh
set -eu
umask 077
storage=$(mktemp -d "$(dirname "$PWD")/backup.XXXXXXXX")
python3.13 -IBSu reproduction/sources.py "$storage/sources" --download
```

This makes eight bundles from GitHub. They cover the website, NetBSD-CS, five Free Computation components including the historical fcbsd archive, and the history of the pinned Window Maker tag. Each bundle is cloned into a temporary mirror, checked with Git and compared against the saved references. All six project archives regenerated from Git must match [revisions.txt](../build/native/revisions.txt). No local remotes, credentials or working directories are included.

Save the printed manifest digest separately. Follow [INPUTS.md](INPUTS.md) to preserve the build and test dependencies alongside the source bundles. Keep these private. Historical packages or signed records can disappear from upstream servers.

### Include the other research projects

For all projects listed on [Free Computation](https://freecomputation.org/), add `--with-research` to **both** the download and verification commands. Use a new destination. The extended snapshot contains eleven Git bundles. It preserves the eight histories above plus the following research repositories. Each restored repository must include the linked revision.

| Project | Topic |
|---|---|
| [arbiter-synthesis](https://github.com/freecomputation/arbiter-synthesis/tree/d5cb81881335ea91dc37a2e24f545a404a9ac0d7) | Coordination and state requirements |
| [theseus](https://github.com/freecomputation/theseus/tree/9bd3fa35c1a7423e97122f855fc6cd0622c76f44) | Guest operating system replacement |
| [theseus-csm](https://github.com/freecomputation/theseus-csm/tree/fcd319578a068da66b57a42c2ddef87a1318efef) | Continuous systems machine |

```sh
storage=$(mktemp -d "$(dirname "$PWD")/projects.XXXXXXXX")
python3.13 -IBSu reproduction/sources.py "$storage/sources" --download --with-research
```

The additional bundles stay separate from the image. The backup process reads their Git histories without checking out or running research code. Use a bare clone to inspect one after verification, for example `git clone --bare "$storage/sources/theseus.bundle" "$storage/theseus.git"`. Git bundles cover committed objects and references. Preserve separate downloads, release assets and external data independently when required.

## Restore offline

Set `storage` to the backup directory and `pin` to its trusted source manifest digest. For eleven bundles, append `--with-research` to the `sources.py` command below. Run the first command from a trusted copy of these tools. If the checkout has been lost, verify `sources/SHA256` against the separate digest and check every bundle with `cksum -a SHA256 -c SHA256` from `sources` before cloning. Compare the recorded revision with your independent record.

```sh
set -eu
umask 077
python3.13 -IBSu reproduction/sources.py "$storage/sources" --verify "$pin"
scratch=$(mktemp -d "$(dirname "$PWD")/restore.XXXXXXXX")
git clone "$storage/sources/netbsd-cs.bundle" "$scratch/replay"
git -C "$scratch/replay" checkout --detach "$(cat "$storage/sources/REVISION")"
cd "$scratch/replay"
saved=$storage/inputs
python3.13 -IBSu reproduction/drill.py "$saved" "$scratch/check"
```

The drill checks the [component archives](components.py) with both make implementations, copy boundaries and deliberate corruption, firmware and driver model tests, the Linux client and Theseus interruption and recovery. Use the [guest](qa/README.md) and [Linux peer](PEER.md) procedures separately for running systems. Keep signing keys and deployment settings separate from these tests.

## Build the four local components

For a clean acquisition, prepare the five-file [CLI input kit](CLI.md) and set `inputs` to its absolute path. Start at the root of the trusted recovery checkout. Allow at least 100 GiB free, enough memory for native Rust and several hours. Complete the download first. The local component builds and installer assembly can then run offline.

```sh
set -eu
umask 077
base=$(mktemp -d "$(dirname "$PWD")/native.XXXXXXXX")
rev=$(cat reproduction/artifacts/REVISION)
git clone --no-local --no-checkout "$PWD" "$base/source"
git -C "$base/source" checkout --detach "$rev"
python3.13 -Bu "$base/source/build/native/fetch.py" "$base/downloads"
python3.13 -IBSu reproduction/compile.py "$base/downloads" "$base/components" --cli-kit "$inputs" --jobs 2
cache=$base/components/cache
python3.13 -IBSu reproduction/restore.py "$cache" "$base/first"
```

For offline compilation replace the download directory with a saved `seed/cache` and omit the clone and fetch steps. `compile.py` copies 832 inputs, ignores any old `tools/` contents and verifies all expected hashes before building. It rebuilds the Theseus worker and both MT7921U test kernels, then builds and tests the CLI. To reuse the independently verified CLI alone, replace `--cli-kit "$inputs"` with `--cli-archive /absolute/path/to/codex-media.tar.gz`. The host kernel and boot settings stay unchanged. See [native build details](../docs/integrated.md).

For two clean CLI builds on the reference toolchain run `python3.13 -IBS reproduction/cli-check.py "$first_port" "$second_port"` with the original build directories. It checks the lock file, executable and archive byte for byte, plus 1,305 compiler artifacts and 115 build script records after normalizing the directory prefix and sorting the records. Only counts and digests are needed for comparison. Keep the detailed reports private.

## Compare two independent images

With `base`, `cache` and the first output from the preceding example, repeat the build in a fresh directory. Prefer an independently verified second copy of the cache if available.

```sh
python3.13 -IBSu reproduction/restore.py "$cache" "$base/second"
python3.13 -IBSu reproduction/media.py "$base/first/image" "$base/second/image" "$base/media"
python3.13 -IBSu reproduction/artifacts/check-filesystem.py "$base/media/netbsd-cs.img" "$base"
```

Compare the [raw image digest](artifacts/SHA256.raw). `media.py` checks separate regular files, including the installer, formatter, registration index and payload. It compares two `gzip -n -6` results, decompresses a copy and verifies SHA-256 and SHA-512. Keep the resulting `SHA256` and `SHA512` files with the two media files. Save the expected digests independently. Keep the images local during review.
