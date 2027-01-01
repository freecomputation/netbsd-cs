# Save the offline inputs

Keep a [source backup](BACKUP.md) and this input copy together in a private place. Choose a separate physical disk if available. The source bundles can recover the code. The input copy keeps the exact dependencies even when an upstream mirror changes. Both contain third-party material. Keep them off public servers.

## Make a copy

Run as an ordinary NetBSD 11.1 amd64 account from the trusted repository root. Prepare these four directories first. The script opens only the pinned files inside each one.

| Argument | Where it comes from | Files selected |
|---|---|---|
| `reports` | [Regenerated review records](README.md#regenerate-the-review-records) | 836 build inputs, nine extra files and two manifests |
| `tools` | [QA preparation](qa/README.md) | Two terminal packages |
| `cli` | [CLI preparation](CLI.md) | Normalized `work.tar` |
| `peer` | [Linux preparation](PEER.md) | Alpine root, 44 packages and their manifest |

Use canonical absolute paths outside Git. Set `reports`, `tools`, `cli` and `peer` to the directories in the table. Set `storage` to an existing private directory you own, mode 0700. Allow at least 7 GiB for this copy in addition to source bundles and scratch builds.

```sh
set -eu
umask 077
python3.13 -IBS reproduction/test-preserve.py
saved=$storage/inputs
python3.13 -IBS -u reproduction/preserve.py "$saved" --save "$reports" "$tools" "$cli" "$peer"
python3.13 -IBS -u reproduction/preserve.py "$saved" --verify
```

Both commands must complete. Expect 896 pinned inputs, 6,317,195,487 bytes and `SHA256` with SHA-256 `881a06ad4e5f468852bb62736a5e87fd773c977d832dc6e4e8c1530716f9a0af`. Save the digest separately. The script never fetches files or runs the installer. It checks a new copy before adding each file and refuses an existing destination. Verify again after moving the copy. Investigate any failure and use a new directory for another run.

## Recover offline

Restore the trusted Git checkout first. The [backup procedure](BACKUP.md) explains how. Use a private scratch directory with enough space for the [build](README.md), [CLI](CLI.md) or [guest tests](qa/README.md). These examples run from the recovered checkout with a maintained `gpgv` installed.

```sh
set -eu
umask 077
python3.13 -IBS -u reproduction/preserve.py "$saved" --verify
cache=$saved/artifacts/seed/cache
python3.13 -IBS -u reproduction/restore.py "$cache" "$scratch/build"
python3.13 -IBS reproduction/prepare.py "$scratch/tools" --saved "$saved" --with-base
python3.13 -IBS -u reproduction/reports.py "$cache" "$scratch/reports" --saved "$saved/artifacts"
python3.13 -IBS reproduction/peer.py "$cache/projects/lc.tar" "$scratch/peer" --saved "$saved/peer/cache"
```

To rebuild the optional CLI independently, use `--saved "$saved/cli/work.tar"` with `cli.py` and the pinned port checkout recovered from the source bundles. The image builder already has its reviewed CLI archive in the saved cache. The recovery commands create fresh private outputs. Guest disks, SSH keys, account settings, logs, machine inventories and generated images are excluded from this input set.
