# Historical NetBSD-CS 11.1 amd64 recovery

**Historical build for comparison only.** The installed target failed a filesystem check. Read the [finding](STATUS.md) and use the [updated recovery tools](https://github.com/freecomputation/netbsd-cs/tree/integration/portable-recovery-11.1/reproduction) for new tests.

This branch preserves the build and test procedures for the [development cycle](CYCLE.md). The installer itself comes from [194517e](https://github.com/freecomputation/netbsd-cs/commit/194517ef3d26b6371e2e700669ad734f3b5c7a64). Building the tip of this branch changes the source embedded in the image. The [recovery command](restore.py) selects the recorded revision automatically.

Start with the [backup and recovery drill](BACKUP.md) to preserve the source repositories, test the component archives and compare independent builds. The [isolated Linux peer](PEER.md) extends the guest tests with a real connection and interrupted transfer.

## Rebuild offline

Use a trusted full checkout, an ordinary NetBSD 11.1 amd64 account, compiler and X11 sets, Git, Python 3.13, a maintained `gpgv`, and the preserved `seed/cache`. Use short absolute paths. Allow 40 GiB of free disk space before guest tests or component builds. Keep inputs read-only for the duration of the build.

```sh
umask 077
git clone --single-branch -b integration/reproduction-11.1 https://github.com/freecomputation/netbsd-cs.git replay
cd replay
git fsck --strict
python3.13 -IBS reproduction/test.py
cache=/absolute/path/to/seed/cache
private=$(mktemp -d "$(dirname "$PWD")/local.XXXXXXXX")
python3.13 -IBS -u reproduction/restore.py "$cache" "$private/build"
raw="$private/build/image/netbsd-cs.img"
python3.13 -IBS reproduction/artifacts/check-filesystem.py "$raw" "$private"
```

The clone is the only network step. Verify the review commit through an independent channel first. The recovery command checks all 836 cache paths and hashes, restores a clean source tree and runs the native builder. It checks the offline archive, installation manifest, [raw image](artifacts/SHA256.raw) and software guide. `--check-only` verifies the signatures, source and inputs in a separate new directory without creating an image. The filesystem test operates on a scratch copy. Follow the [guest procedure](qa/README.md) to test installation and rollback.

The 7,516,192,768-byte BIOS image has SHA-256 `2ff12bbd63f8ac7b858b7c8251c5de05601412ded705ee9bd9915652de0470aa`. Keep `cache.SHA256` with the inputs. Its SHA-256 is `3534b0d0061b6836001492846ce4d801962346c82416923f68fe857165f24508`. A matching hash tests equality. Check the [release and advisory keys](../docs/integrated.md) independently.

For an isolated replay without a system verifier, `--archived-verifier` extracts five checked files from the already verified packages into the new output. Review the risk first. The archived GnuPG package has two matches in the frozen audit, which uses a legacy SHA-1 signature. No package hooks or system installation are needed.

## Recover missing inputs

- An intact installer contains its own [offline recovery data](../docs/rebuild.md). A recovered `cache` can also be used with the command above.
- For original acquisition and the four independent component builds, follow the [native instructions](../docs/integrated.md) in a clean checkout of the recorded revision. See the [six source pins](../build/native/revisions.txt) and [four output hashes](../build/native/components.txt). The [optional CLI](CLI.md) needs its own prepared dependency tree. The original CLI build varied across directories. Keep its verified archive for exact assembly.
- **Git alone cannot recover vanished third-party bytes.** Keep the complete cache locally, including `pkg/pkg_summary.bz2` and `audit/pkg-vulnerabilities`. On 1 January 2027 both official mirrors returned a package summary missing 213 unrelated records. All 792 selected records agreed, but the file digest changed. The original matches the quarterly SHA-512 list. Preserve the original bytes and check new snapshots separately. Do not change the pins to make a download pass.

For a separate build that can tolerate unrelated mirror changes, see the [portable branch](https://github.com/freecomputation/netbsd-cs/blob/integration/portable-11.1/docs/archives.md). It rebuilds the index from verified archives and checks installed package metadata. Keep the two caches, revisions and image digests separate.

## Regenerate the review records

Use a new private directory, the same cache, `xmllint` and about 7 GiB of additional space. This independent run verifies the input signatures and creates another seed. The normalized Git bundle contains exactly the recorded history. Its byte order can differ from a bundle made by a local Git packing configuration.

```sh
python3.13 -IBS reproduction/test-artifacts.py
python3.13 -IBS reproduction/test-inputs.py
python3.13 -IBS -u reproduction/reports.py "$cache" "$private/reports" --download
python3.13 -IBS reproduction/settings.py "$private/reports"
cd "$private/reports"
cksum -a SHA256 -c SHA256.reports
cksum -a SHA256 SHA256.reports
```

`--download` retrieves nine additional pinned files for the quarterly index, build recipes, license evidence and XML schema. Use `--saved /absolute/path/to/previous/reports` instead for offline replay. The isolated `--archived-verifier` option has the same limitations as above. The expected `SHA256.reports` digest is `c2457954191a982dd3b91e958588b7c4fddedea1916e50ab3de1ad90b6b5afa7`.

Open `catalog/index.html` locally. Review `validation/` for planned software, advisory impact, archive modes and program-specific PaX flags. The NetBSD tools `paxctl` and `readelf` cross-check all 96 exceptions. These are archive flags before any installation hooks. The XML describes 836 inputs. The frozen audit deliberately returns a warning for the optional software. The evidence includes build recipes and possible source references. Redistribution rights and a complete corresponding source archive still require review. See the [read-only host checks](host/README.md) for separate machine-local checks.

## Scope

The 46-package foundation is the default. The [profiles](../docs/software.md) offer all 29 original core requests, 18 optional requests and 57 additional direct selections. The 24 December 2026 database flagged 31 optional versions, with no matches among the 300 versions in foundation, languages and extended combined. Recheck current advisories and redistribution rights before considering a release. Physical compatibility requires separate trials.

Keep caches, images, compiler output, logs, credentials, machine inventories and test disks outside Git. The scripts in `artifacts/` support a private review directory. They do not include its data. This is a development record with no release signature.
