# NetBSD-CS recovery and verification

**Start with [the rebuild guide](reproduction/README.md).** This branch contains the recovery tools for the [recorded NetBSD 11.1 amd64 source revision](reproduction/artifacts/REVISION). Building this branch directly would change the embedded source and image checksum. `restore.py` and `drill.py` select the recorded revision automatically.

| Goal | Instructions |
|---|---|
| Prepare a USB stick and check an X200 | [X200 field test](reproduction/X200.md) |
| Restore the repositories or check a complete local backup | [Backup and recovery](reproduction/BACKUP.md) |
| Preserve dependencies, tools and test inputs | [Offline inputs](reproduction/INPUTS.md) |
| Build and compare the full image | [Reproduction](reproduction/README.md) and [CLI](reproduction/CLI.md) |
| Test the installation, optional kernels and Linux peer in isolation | [Guest tests](reproduction/qa/README.md), [kernel boots](reproduction/KERNELS.md) and [peer tests](reproduction/PEER.md) |
| Review software, planned work and security | [Workstation](DISTRIBUTION.md), [development cycle](reproduction/CYCLE.md) and [host checks](reproduction/host/README.md) |

## Check a private copy before restoring

Use a trusted checkout on NetBSD 11.1 and a manifest digest saved independently at backup time. Set `directory` to the absolute path of one `sources` or `inputs` snapshot and `pin` to the SHA-256 of its top-level `SHA256` file.

```sh
python3.13 -IBS reproduction/test-copy.py
python3.13 -IBS reproduction/check-copy.py "$directory" "$pin"
```

The [standalone check](reproduction/check-copy.py) reads the manifest and files without running code from the snapshot. It checks ownership, private permissions, contents and completeness. It rejects shared files, links and extra entries. Use directories with mode 0700 and files with mode 0600 or 0700. After this check, run the [offline restore](reproduction/BACKUP.md#restore-offline) to test Git history, signatures and rebuilding.

Keep private files, keys, logs, binaries, packages and guest drives outside Git. This source backup is for development. Review current advisories, physical hardware and redistribution rights before release.
