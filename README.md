# NetBSD-CS recovery and verification

**Start with [the rebuild guide](reproduction/README.md).** This branch contains the recovery tools for the [recorded NetBSD 11.1 amd64 source revision](reproduction/artifacts/REVISION). Building this branch directly would change the embedded source and image checksum. `restore.py` and `drill.py` select the recorded revision automatically.

| Goal | Instructions |
|---|---|
| Restore the repositories or check a complete local backup | [Backup and recovery](reproduction/BACKUP.md) |
| Preserve dependencies, tools and test inputs | [Offline inputs](reproduction/INPUTS.md) |
| Build and compare the full image | [Reproduction](reproduction/README.md) and [CLI](reproduction/CLI.md) |
| Test the installation and a real Linux peer in isolation | [Guest tests](reproduction/qa/README.md) and [peer tests](reproduction/PEER.md) |
| Review software, planned work and security | [Workstation](DISTRIBUTION.md), [development cycle](reproduction/CYCLE.md) and [host checks](reproduction/host/README.md) |

Keep private files, keys, logs, binaries, packages and guest drives outside Git. This source backup is for development. Review current advisories, physical hardware and redistribution rights before release.
