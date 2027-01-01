# Test the optional kernels in isolation

Use the [installation test](qa/README.md) through `cold`. Shut that guest down. Start in the trusted recovery checkout on NetBSD 11.1 amd64. Use the same ordinary account and private `work` directory as the installation test. Use a maintained x86-64 QEMU with TCG.

```sh
python3.13 -IBSu reproduction/kernels.py "$work/tools" "$work/vm-1"
```

The [test](kernels.py) takes an exclusive lock on the stopped 48 GiB guest disk. It starts three separate QEMU processes with disposable overlays, a serial console, the `max` CPU model and no network adapter. No host disk or USB device is attached. Each boot checks the installed revision, running kernel name and securelevel. The test checks the private serial log for selected I/O and kernel errors before discarding the overlay.

1. Let the default boot menu expire. Require GENERIC and verify both optional kernel files against the [component hashes](../build/native/components.txt).
2. Use the boot prompt once to start `netbsd.mt7921u` from the installed project directory. Require MT7921U.
3. Use a fresh overlay for `netbsd.mt7921u-probe`. Require MT7921UPROBE.

The [shared snapshot code](overlay.py) also serves the [Linux peer test](PEER.md). Only the two [pinned terminal archives](qa/inputs/SHA256) come from the prepared tools. Python code and the reference record come from this checkout. Both tests require the expected `cold.passed` revision and check disk identity, size and modification time on exit.

For a historical test with the [verified archived runtime](qa/README.md#reference-emulator), append `--qemu-root "$work/runtime"` after reviewing its advisory matches. Keep the machine and guest offline. A successful boot establishes that the kernel starts in this emulator. It cannot establish USB firmware loading, association, throughput or recovery on physical hardware. Leave the workstation boot configuration unchanged.
