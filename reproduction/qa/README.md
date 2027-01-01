# Test the installer in a disconnected guest

Start in a trusted full checkout on NetBSD 11.1 amd64. Use an ordinary account, Git, Python 3.13, curl and a maintained x86-64 QEMU. Keep the [image](../artifacts/SHA256.raw), credentials, consoles, logs and virtual drives in private directories outside Git. Use short absolute paths without spaces. Allow 48 GiB for each sparse target, 7 GiB for the altered image and 48 GiB for a temporary filesystem copy.

## Install and check the default selection

```sh
set -eu
umask 077
image=/absolute/path/to/netbsd-cs.img
work=$(mktemp -d "$(dirname "$PWD")/trial.XXXXXXXX")
python3.13 -IBSu reproduction/prepare.py "$work/tools" --download --with-base
cd "$work/tools/qa"
cksum -a SHA256 -c SHA256
python3.13 -IBS test.py
qa_run() {
    python3.13 -IBSu run.py --image "$image" --memory 2048 "$@"
}
qa_run install "$work/vm-1"
python3.13 -IBS verify-target.py "$work/vm-1" --layout-only
qa_run foundation "$work/vm-1"
qa_run cold "$work/vm-1"
python3.13 -IBSu verify-target.py "$work/vm-1"
```

For offline use replace `--download` with `--saved /absolute/path/to/inputs` from the [input backup](../INPUTS.md). The [preparation script](../prepare.py) checks the source bundle, terminal packages, quarterly index and base set. A completed [recovery drill](../BACKUP.md) already provides `tools/qa`.

Each phase boots with no network adapter or host disk. The installer and QA disc are read-only. Use a new guest number after a partial installation. A successful phase leaves a `.passed` file. The default CPU is `core2duo`. For a second trial use `--cpu max` throughout with a new guest.

- `install` checks the image, target, GPT, swap, FFS and rejection of unsafe account choices.
- `foundation` boots without the installer. It checks 46 package builds, 20 labs, 45,446 base files, access, services, entropy, PaX, the catalog, system tests, signed updates, two rollbacks and rejection of altered data.
- `cold` checks persistence and three labs after a reboot.
- Check the stopped disk with `verify-target.py`. It compares both GPT copies and every UFS2EA alternate superblock against the primary format, geometry and filesystem ID. The full check runs all five read-only `fsck_ffs` phases on a copy. `--layout-only` skips that copy and filesystem pass. Add `--different-from "$work/vm-3"` to compare identifiers with another stopped installation.

## Exercise the optional selections

```sh
qa_run refusal "$work/vm-2"
qa_run courses "$work/vm-1"
qa_run practice "$work/vm-1"
```

`refusal` changes one byte in a separate installer. Require rejection before disk selection, zero writes and an empty target. `courses` adds languages and extended tools for 300 packages with no matches in the signed 24 December 2026 data. `practice` runs examples for each installed profile as the student.

Review [software](../../docs/software.md) and the advisory report first. The next two trials explicitly accept flagged tools after testing the default refusal. Use isolated disposable guests only.

- After `courses`, run `qa_run optional "$work/vm-1" --accept-advisories` for workstation, mathematics, systems, writing and desktop. Expect 792 versions, 31 with advisory matches, 22 labs and 96 files with PaX exceptions. Repeat `practice` and the full filesystem check. With the desktop installed, [the Chalk test](guest/chalk.sh) builds Window Maker in a temporary student home and starts a local Xvfb display with a fresh cookie and TCP disabled. It checks window visibility, rejects access without the cookie and verifies the stock binary after switching back.
- On a second installation after `cold` and before `courses`, run `qa_run rebuild "$work/vm-3" --accept-advisories` to rebuild as the student using temporary tools from the installer. Check the raw image digest and unchanged foundation selection.

[Package checks](guest/pkgcheck.sh) require the exact file totals and diagnostics. For 300 and 792 versions, Findlib hooks update the OCaml search path. Require the precise SHA-256, owner, permissions and directory checks. [Safety checks](guest/safety.sh) allow only the pinned D-Bus launch helper when its package is installed and require the daemon to be inactive. Reconstruct those expectations with [registrations.py](../registrations.py).

## Reference emulator

Archived QEMU 11.1.4 and LZO have advisory matches. For a historical replay only, put a private copy of [qemu.py](qemu.py) and [qemu-files.tsv](qemu-files.tsv) in a `qa` directory beside a full regenerated report tree named `artifacts`. Run `python3.13 -IBS qemu.py` there. After reviewing the warnings, use `--extract "$work/runtime"` and `--verify "$work/runtime"` with that script. It copies 39 pinned members. Add `--qemu-root "$work/runtime"` to `run.py` only for this isolated test. Guest results cannot establish hardware compatibility, current security or redistribution rights.
