# Reproduce NetBSD-CS 11.1 amd64

The [distribution](https://github.com/freecomputation/netbsd-cs/commit/ded78bec7139f23c923e5b867fc427e40ad82547) and the recovery tools have separate commits. The commands below select that exact distribution. The [7 GiB BIOS image](artifacts/SHA256.raw) has SHA-256 `dd9e4a95233475bf1d79cf75e5f45a25882561d7014eb9b5c825d3df240a991d`. Keep an independently trusted copy of the reference digests and verify the [NetBSD key fingerprints](../docs/integrated.md) before use.

Use an ordinary NetBSD 11.1 amd64 account with compiler and X11 sets, Git, Python 3.13, GNU make, a maintained `gpgv` and `xmllint`. Start with a full checkout in a private directory. Use short absolute paths without spaces and allow 50 GiB of scratch space for an offline recovery. Component builds and guest disks need more.

```sh
set -eu
umask 077
git clone --single-branch -b integration/portable-recovery-11.1 https://github.com/freecomputation/netbsd-cs.git replay
cd replay
git fsck --strict
private=$(mktemp -d "$(dirname "$PWD")/recovery.XXXXXXXX")
python3.13 -IBS reproduction/test.py
```

The [shared build record](artifacts/build-info.json) pins the source revision, source bundles, cache, seed, image outputs and review manifest. The tests check the record against `REVISION` and `SHA256.raw`. Verify the checkout against a trusted commit before using these values. An internally consistent set of checksums alone cannot establish who supplied it.

## Choose a recovery path

**If the checkout is lost**, [recover.py](recover.py) can restore it and run the drill from local files. Prepare this while the trusted checkout is available. Set `storage` to the private directory containing [sources](BACKUP.md) and [inputs](INPUTS.md). Keep the printed digest and the trusted digest of `sources/SHA256` separately.

```sh
set -eu
umask 077
mkdir -m 700 "$storage/recovery"
cp reproduction/recover.py reproduction/check-copy.py "$storage/recovery/"
(cd "$storage/recovery" && cksum -a SHA256 recover.py check-copy.py > SHA256 && cksum -q -a SHA256 SHA256)
```

To recover, set `tools_pin` and `source_pin` to those two saved values, in that order. Set `out` to a new absolute path under a private scratch directory. Only use a trusted source snapshot. Recovery runs code from its recorded commit.

```sh
set -eu
umask 077
cd "$storage"
test "$(cksum -q -a SHA256 recovery/SHA256)" = "$tools_pin"
(cd recovery && cksum -a SHA256 -c SHA256)
python3.13 -IBSu recovery/recover.py sources "$source_pin" inputs "$out"
```

This checks both snapshots, stages the source bundles independently, restores the exact checkout under `replay`, verifies all eight or eleven histories and runs the drill under `drill`. The last command also accepts `--check-only` for a rehearsal without building the image. If the two snapshots are stored separately, pass their absolute paths in place of `sources` and `inputs`.

**With a complete [input backup](INPUTS.md)**, set `saved` to the absolute path of the saved `inputs` directory. After the clone the drill works offline.

```sh
python3.13 -IBSu reproduction/drill.py "$saved" "$private/drill"
```

The drill runs the recovery tests, verifies 896 inputs, prepares the [guest tools](qa/README.md), checks the project components and rebuilds the installer, catalog and review records. The image is `drill/build/image/netbsd-cs.img` under the private directory. Add `--check-only` for input, signature and guest tool checks without an image build.

**With only the 836 build inputs**, set `cache` to the absolute path of `seed/cache`. A verified installer can also [recover its own cache](../docs/rebuild.md).

```sh
python3.13 -IBSu reproduction/restore.py "$cache" "$private/build"
raw=$private/build/image/netbsd-cs.img
python3.13 -IBS reproduction/artifacts/check-filesystem.py "$raw" "$private"
```

The cache manifest has SHA-256 `308d0624a47eec6dadcb48e9441857029944ab14ad3826f21c692ccce0f42266`. The builder checks the payload, installer, formatter, registration index, installation manifest, raw image and offline guide. The filesystem check uses a separate scratch file.

**Starting from public sources**, follow the [component build](BACKUP.md#build-the-four-local-components). The fetcher rebuilds the [package summary](../docs/archives.md) from the 792 locked archives. Changes to unrelated packages on the mirror no longer affect the selection. The signed advisory snapshot and the individual archives must still match. Preserve the exact inputs locally in case a public file disappears.

## Regenerate the review records

The full drill already does this. With only a cache, use the following commands to fetch nine pinned review inputs, rebuild the records and check package installation effects. For offline replay replace `--download` with `--saved "$saved/artifacts"`.

```sh
reports=$private/reports
python3.13 -IBSu reproduction/reports.py "$cache" "$reports" --download
python3.13 -IBS reproduction/registrations.py "$reports"
python3.13 -IBS reproduction/settings.py "$reports"
python3.13 -IBS "$reports/source/tests/protected-programs.py" "$reports"
(cd "$reports" && cksum -a SHA256 -c SHA256.reports && cksum -a SHA256 SHA256.reports)
```

Expect `e31c442daa92dee168b049eb1f38190b2e033f0ed24934f6c0215bccb0469b61` for `SHA256.reports`. Open `catalog/index.html` locally. Inspect `validation/`, license evidence and the CycloneDX inventory. The XML covers all 836 image inputs. The normalized source bundle and the original native Git bundle can have different packing even when both identify the recorded commit.

## Check a stopped test guest

After the [disconnected trials](qa/README.md), run `python3.13 -IBS reproduction/diagnostics.py /absolute/path/to/vm-1` from the recovery checkout. It counts selected messages in private serial logs. Exit 1 means at least one warning, including corrected transfers. Keep the logs private, check the stopped filesystem and repeat the affected trial on an idle machine. A zero count only covers the selected patterns in the available logs. Check the individual phase results separately.

## Security and scope

- The 46-package foundation is the default. The [profiles](../docs/software.md) cover 29 core requests, 18 optional requests and 57 additional direct selections. The signed 24 December 2026 data flags 31 optional versions. Foundation, languages and extended together cover 300 versions with zero matches in that snapshot.
- The historical advisory file uses a legacy SHA-1 signature. Only for an isolated replay without a system verifier, `--archived-verifier` on `drill.py`, `restore.py` or `reports.py` extracts five checked files without running package hooks. The archived GnuPG package has two advisory matches.
- Keep images, dependencies, private keys, test accounts, logs, [host records](host/README.md) and VM disks outside Git. Recheck current advisories, redistribution terms, corresponding source and physical compatibility before any release. Follow the [development cycle](CYCLE.md) and [disconnected tests](qa/README.md).
