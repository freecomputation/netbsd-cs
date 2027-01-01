# Free Computation development cycle

NetBSD-CS is the workstation distribution. Keep one installer, package selection and teaching catalog. Maintain each component in its own repository. Review full revisions and hashes before integration. Keep the historical workstation archive available for reference and its disk scripts outside the installation path.

## Order of operations

| Order | Goal | Evidence for the next candidate |
|---|---|---|
| 1 | UNIX programming materials | Regenerate the exercises. Run both make implementations, check copies at buffer boundaries and require detection of changed data. |
| 2 | [Linux Communicator](https://github.com/freecomputation/lc/tree/integration/netbsd-client) | Exercise the client and an unprivileged Linux peer. Test literal arguments, byte streams, exit status, interrupted output and reconnect in a private lab. |
| 3 | [NetBSD-CS](https://github.com/freecomputation/netbsd-cs/tree/integration/portable-11.1) | Check the signed NetBSD release and advisory data. Reject invalid setup choices. After removing the installer, check package builds, entropy, securelevel, PaX, services and ordinary-user access. Test upgrade refusals and rollback. |
| 4 | [Software](../docs/software.md), books and labs | Compare the original plan with all eight profiles. Keep the default small. Run foundation labs, then exercise each optional profile in a disconnected guest. Check the expected advisory refusal before a reviewed test override. |
| 5 | Components | Test [MT7921U](https://github.com/freecomputation/mt7921u/tree/integration/native-rebuild) kernels separately with GENERIC as the default. Exercise [Theseus](https://github.com/freecomputation/theseus-ccm) interruption and recovery. Check the [optional CLI](https://github.com/freecomputation/codex-netbsd/tree/integration/portable-media) against local fixtures and inspect notices. Use an isolated display for Chalk. |
| 6 | [Reproduction](README.md) | Restore inputs into fresh directories. Build each local component independently. Compare image bytes and deterministic compression. Repeat [guest installation](qa/README.md), check the filesystem after shutdown and require new local identifiers. |
| 7 | Physical checks | Use an authorized spare disk, console and tested recovery path. Record each hardware model separately. Check boot, storage, input, X11, suspend, networking and recovery. A virtual CPU model cannot qualify physical hardware. |
| 8 | Release review | Refresh advisories, verify key fingerprints independently, review redistribution terms and corresponding source, and document remaining limits. Get approval for the exact contents and checksums. Keep signing material separate. |

## Repeat on every change

1. Write the expected behavior, failing test and recovery steps. Record the old revision before changing a component.
2. Fix and retest the component. Keep a separate review branch. Compare the remote Git tree with the reviewed local tree.
3. Update [source pins](../build/native/revisions.txt) and [component hashes](../build/native/components.txt) only in a new distribution revision. Regenerate the catalog, image, software inventory and test evidence for that revision.
4. Keep full local copies of inputs, source bundles, tools and checksums. Test the recovery path from a fresh clone. Exclude machine details, account data, credentials, private logs and test disks from Git.
5. Record differences and remaining decisions. A branch backup does not authorize a release, tag, deployment or website announcement.

This [candidate](artifacts/REVISION) rebuilds the package index from 792 verified archives and checks installed package records and program protections. Keep the [previous build](https://github.com/freecomputation/netbsd-cs/tree/4da4c875b89229a4544b3168aaee6cc6cb273350/reproduction) for comparison only. Its formatter wrote inconsistent backup superblocks. Check the [formatter change](../docs/formatter.md) on every new image.
