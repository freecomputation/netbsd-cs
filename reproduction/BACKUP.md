# Backup and recovery drill

Run from a trusted, full checkout of `integration/reproduction-11.1` with an ordinary NetBSD 11.1 amd64 account, Git and Python 3.13. Keep the whole backup outside Git. A private directory on the same disk protects against accidental edits. It cannot protect against loss of that disk.

## Preserve the public source histories

```sh
set -eu
umask 077
private=$(mktemp -d "$(dirname "$PWD")/backup.XXXXXXXX")
python3.13 -IBS reproduction/test-sources.py
python3.13 -IBS -u reproduction/sources.py "$private/sources" --download
```

This downloads the public branches and tags of the website, NetBSD-CS and the five Free Computation component repositories, including the historical fcbsd archive. It also fetches the history of the selected Window Maker tag. The backup uses new bare clones. No local remotes, home directory, Git credentials or working files are needed. Each bundle is restored and checked before the final manifest is written. The six project tar archives regenerated from Git must match [revisions.txt](../build/native/revisions.txt). The source snapshot also checks the recovery commit, the package build verification change, the revised CLI port and the website change.

Keep the printed manifest digest separately. On recovery, set `pin` to that trusted 64-digit value. Use the original backup directory and a fresh scratch directory for all outputs. This step needs no network access.

```sh
python3.13 -IBS -u reproduction/sources.py "$private/sources" --verify "$pin"
scratch=$(mktemp -d "$(dirname "$PWD")/restore.XXXXXXXX")
git clone "$private/sources/netbsd-cs.bundle" "$scratch/replay"
git -C "$scratch/replay" checkout --detach "$(cat "$private/sources/REVISION")"
cd "$scratch/replay"
```

## Preserve third-party inputs locally

The [offline input backup](INPUTS.md) copies and verifies the required files from the prepared build, review and test directories. It omits guest credentials and requires no network access.

Keep a complete verified `seed` from the [native build](../docs/integrated.md), the [CLI input directory](CLI.md), the nine extra [review inputs](README.md), and the [QA inputs](qa/README.md). Verify the saved checksums before use. Public mirrors change over time. A source bundle alone cannot recreate a removed binary package, historical summary or signed advisory database. Save new snapshots separately when revising any pin. Preserve the old verified media for rollback. Keep credentials, live accounts, private keys and test disks separate from these inputs.

## Test the component archives

Set `cache` to the absolute path of a verified `seed/cache`. Use the compiler sets, BSD make and GNU make. The following command makes a temporary working copy, verifies the pinned project archives and worker binary and runs the tests as the current user.

```sh
python3.13 -IBS reproduction/components.py "$cache"
```

It checks the Linux Communicator client with a stub, firmware hashes, the USB driver model, all six UNIX exercises with both make implementations, seven copy lengths and intentional corruption. It runs eight additional labs, including Theseus with and without interrupted execution. Use the [isolated peer test](https://github.com/freecomputation/lc/blob/287b3ad70053a9c85b3441089fe2bf3b35ee26ee/tests/transport.md) for real Linux communication. Hardware tests require a separate recovery plan.

## Rebuild twice and compare the files

Use the [offline procedure](README.md) for two new output directories. Prefer independently verified copies of the cache. The example uses one read-only cache. Allow space for both builds, the uncompressed comparison copy and two compressed files.

```sh
python3.13 -IBS reproduction/test-media.py
for name in first second; do
    python3.13 -IBS -u reproduction/restore.py "$cache" "$scratch/$name"
done
python3.13 -IBS -u reproduction/media.py "$scratch/first/image" "$scratch/second/image" "$scratch/media"
python3.13 -IBS reproduction/artifacts/check-filesystem.py "$scratch/media/netbsd-cs.img" "$scratch"
```

For revision `194517ef3d26b6371e2e700669ad734f3b5c7a64`, the raw image is 7,516,192,768 bytes with SHA-256 `2ff12bbd63f8ac7b858b7c8251c5de05601412ded705ee9bd9915652de0470aa`. Two NetBSD 11.1 `gzip -n -6` runs returned 4,574,913,920 bytes each with SHA-256 `37d7bfb321e0178e85240ee2aeee4a25076935dd79ef7e68920d3027b61ff9cc`. These are development checksums.

`media.py` compares the two revisions, installer executables, distribution archives, installation manifests, checksums, offline payloads and raw images. It refuses hard links to the same file. It requires the reviewed raw digest, compares two `gzip -n -6` outputs, checks the decompressed bytes and verifies SHA-256 and SHA-512 with NetBSD `cksum`. Use `--sha256` only for a separately reviewed image revision. Discard incomplete output after investigating a failure. Keep the evidence local and follow the [development cycle](CYCLE.md) before considering any release.
