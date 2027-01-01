# Offline installation tests

Use a regular NetBSD 11.1 amd64 account on a dedicated test system. Start from a trusted full checkout, with Git, Python 3.13, curl and a maintained QEMU for x86-64. Keep the [candidate image](../artifacts/SHA256.raw) and all generated files outside the checkout. The installer and the English serial console are specific to the [recorded revision](../artifacts/REVISION).

## Prepare from the repository root

```sh
umask 077
image=/absolute/path/to/netbsd-cs.img
work=$(mktemp -d "$(dirname "$PWD")/trial.XXXXXXXX")
python3.13 -IBS reproduction/prepare.py "$work/tools" --download --with-base
cd "$work/tools/qa"
cksum -a SHA256 -c SHA256
python3.13 -IBS test.py
qa_run() {
    python3.13 -IBS run.py --image "$image" "$@"
}
qa_run install "$work/vm-1"
qa_run foundation "$work/vm-1"
qa_run cold "$work/vm-1"
```

[prepare.py](../prepare.py) packs only the recorded history in a fixed order. It checks the bundle, two terminal packages and the archived SHA-512 index. `--with-base` adds the NetBSD base archive for the refusal test. To stay offline, replace `--download` with `--saved /absolute/previous/tools` pointing to a previously prepared tree containing `qa/inputs` and `artifacts`. No package hooks run. Supply the verified 7 GiB raw image separately.

Allow 48 GiB per sparse virtual drive and up to 48 GiB of scratch space. Use short canonical paths without spaces. The VM has no NIC, physical drive or shared directory. The installer and QA CD are read-only. The writable target is a new regular file. The default CPU is `core2duo` with 1536 MiB. For a second trial pass `--cpu max --memory 2048` throughout, with a new guest number.

`install` checks the image digest, target identity, negative defaults, GPT, FFSv2, swap and installer account rules. The installer must reject an empty password, a missing second user and an invalid name. `foundation` boots without the USB drive and checks ordinary user access, 20 labs, package versions, the catalog, offline audit, listeners, kernel and 45,446 static files. It runs four system test groups, signed updates, two rollbacks and deliberate corruption tests. `cold` checks persistence and runs three labs after a fresh boot.

## Additional trials

```sh
qa_run refusal "$work/vm-2"
qa_run courses "$work/vm-1"
qa_run practice "$work/vm-1"
python3.13 -IBS verify-target.py "$work/vm-1"
```

`refusal` changes one byte in a separate 7 GiB image. The installer must stop before disk selection. Both the emulator write counters and the full blank drive are checked. `courses` adds languages and extended tools for 300 distinct packages including foundation. `practice` exercises the installed profiles, including a local Git history, CMake and a libevent timer. Run it again after adding profiles.

Read the [software notes](../../docs/software.md) and the pinned advisory report before testing optional packages. Only on isolated, disposable guests, after explicit review, the following commands check the refusal first and then exercise the override.

- After `courses`, `qa_run optional "$work/vm-1" --accept-advisories` installs workstation, mathematics, systems, writing and desktop. It runs 22 labs and checks profile membership, package files, advisory messages and examples. This can take hours.
- On a separate guest after `cold` and before `courses`, `qa_run rebuild "$work/vm-3" --accept-advisories` uses the verified USB drive and temporary tools including flagged Python and GnuPG versions. It compares the rebuilt image with the pin and checks the original package set.

With both guests powered off, `python3.13 -IBS verify-target.py "$work/vm-3" --different-from "$work/vm-1"` checks for reused drive, partition or filesystem identities. The full check validates GPT and UFS2 and runs read-only `fsck_ffs` on a separate file. Use `--layout-only` to omit that copy and filesystem pass.

## Reference emulator and privacy

The archived QEMU 11.1.4 and LZO have advisory matches. The optional [qemu.py](qemu.py) replay needs the complete archived package cache, lock, catalog and quarterly index beside the QA directory. The minimal setup above omits those archives. With a trusted complete kit, run `python3.13 -IBS qemu.py`, review the warnings, then use `--extract "$work/runtime"` and `--verify "$work/runtime"` with that script. It copies only the [39 pinned members](qemu-files.tsv). Pass `--qemu-root "$work/runtime"` to `run.py` only for this isolated replay.

Each successful phase leaves a `.passed` file. After a partial install use a new guest number. Keep all consoles, logs, `ephemeral` credentials and disks private. Never commit them. VM results cannot establish physical compatibility, current security or redistribution rights.
