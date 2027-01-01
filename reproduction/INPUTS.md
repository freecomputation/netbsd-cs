# Preserve the offline inputs

Keep this copy with the [source bundles](BACKUP.md). The source history preserves the code. The input copy preserves third-party bytes even if mirrors change. Keep both outside Git in private storage. For each new revision use a fresh destination and keep older verified copies available for comparison.

## Save and verify

Use absolute paths from the trusted recovery checkout. Set `storage` to an existing directory you own with mode 0700. Allow at least 7 GiB for the input copy in addition to compiler workspaces and source bundles. Prepare the following directories first.

| Argument | Preparation | Files copied |
|---|---|---|
| `reports` | [Review records](README.md#regenerate-the-review-records) | 836 build inputs, nine extra files and two manifests |
| `tools` | [QA tools](qa/README.md) | Two terminal packages |
| `cli` | [CLI input kit](CLI.md) | Normalized `work.tar` |
| `peer` | [Linux peer](PEER.md) | Alpine root, 44 packages and manifest |

```sh
set -eu
umask 077
saved=$storage/inputs
python3.13 -IBSu reproduction/preserve.py "$saved" --save "$reports" "$tools" "$cli" "$peer"
python3.13 -IBSu reproduction/preserve.py "$saved" --verify
```

Both commands must succeed. Expect 896 pinned files, 6,312,849,691 bytes and a `SHA256` manifest with SHA-256 `bbb1d83af3da08522bd8a9fa1df34fdc3ebe529c583c6881e0a5b7510247c3ba`. Keep the digest separately. Verify again after any transfer. The script excludes generated guest drives, network credentials, private logs, machine inventories and test keys, including `client.tar` and `guest.cpio`.

## Test the copy offline

Use the [source restoration instructions](BACKUP.md#restore-offline) first. From that checkout, use a new private scratch directory. The drill checks input contents and signatures, rebuilds the [image and reports](README.md) and prepares the guest tools. It verifies the 896 saved files again after the full build. To check the inputs without an image build, append `--check-only`.

Use `drill.py` or `restore.py` when working from the backup. They give the image builder a separate, hash-checked copy of the 836 cache files. Allow an extra 5 GiB for staging. The native builder can hard-link its inputs into the scratch tree on the same filesystem. Use a disposable copy for direct calls to `workstation.py build` or the seed's `rebuild.sh`. A backup verification failure after a direct build can indicate shared files even when the digests match. Preserve the originals, make an independent copy from verified inputs and repeat the verification.

```sh
scratch=$(mktemp -d "$(dirname "$PWD")/test.XXXXXXXX")
python3.13 -IBSu reproduction/drill.py "$saved" "$scratch/check"
```

For a separate offline CLI build, restore its repository from the saved bundle. This command recreates the five-file kit from the saved dependency archive. No user configuration is needed.

```sh
port=$scratch/port
git clone "$storage/sources/codex-netbsd.bundle" "$port"
git -C "$port" checkout --detach ff34cb7b7acbc24ef22e5633742c42a370565140
python3.13 -IBSu reproduction/cli.py "$port" "$scratch/cli" --saved "$saved/cli/work.tar"
```

Follow [CLI.md](CLI.md) or pass `--cli-kit "$scratch/cli"` to [compile.py](compile.py). For the isolated peer trial, use `--saved "$saved/peer/cache"` with `peer.py` to generate fresh test credentials. Never reuse credentials from another installation.
