# Check the installed NetBSD base system

For a full native 11.1 amd64 installation, run `csupdate verify-base`. The check reads the installed system and reports differences. It never changes the files it checks or downloads anything. It needs temporary working space in `/tmp`. Try `csupdate verify-base --quick` for a short check of the on-disk kernel and release records. Use the local administrator console if the ordinary account cannot read a required file.

The full check verifies the following against the original NetBSD 11.1 amd64 release.

- The file `/netbsd` must match the stock GENERIC kernel. A different kernel gives a review result and the remaining checks still run. This does not identify the kernel currently in memory.
- The 16 selected `/etc/mtree/set.*` records must match the reviewed copies before any are parsed.
- The sorted list of static file checksums must match the independent reference before any paths from it are read. The full command then compares the contents of 45,446 files with those digests.

A nonzero exit means the comparison was incomplete or something differed. A local kernel, a partial installation or a legitimate security update can produce differences. Compare them with the maintenance log and the corresponding official release or patch records. Never undo a security update just to match this reference. If you suspect tampering, use a separately verified, trusted environment to inspect the disk.

The check covers regular file contents listed with SHA-256 under `/bin`, `/sbin`, `/lib`, `/libexec`, `/rescue`, `/stand` and `/usr`, excluding `/usr/local` and `/usr/pkg`. It cannot establish directory permissions, link targets, the absence of extra files, bootloader integrity or the safety of mutable settings. Check installed package files separately with `pkg_admin check`. Use `csupdate offline verify` for the saved library and package archives, and `csupdate security` for running policy and installed package advisories. See [maintenance and recovery](updates.md).

## Reproduce the reference

The three SHA-256 pins are in [cs-base](../libexec/cs-base). First [authenticate the release sets](integrated.md) using the independently verified NetBSD release key, signed NetBSD-11.1 hash list and pinned set index. In a private directory run the following from a clean checkout with `cache` set to the absolute path of those verified inputs. The check uses the original archives. There is no need to trust the installed mtree records to derive reference hashes.

```sh
python3.13 -B tests/release-records.py "$cache"
```

The reference generator hashes `./netbsd` from `kern-GENERIC.tar.xz`, then each exact `./etc/mtree/set.NAME` file from the 16 matching binary archives in the order in the script. The aggregate pins use the NetBSD `SHA256 (./path) = hex` format with one newline per record. The last pin covers the sorted, deduplicated static paths and their recorded digests. Review the selection, escapes, counts and known operating system changes when targeting another release.
