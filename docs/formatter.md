# Verify the installer's filesystem formatter

NetBSD 11.1 amd64 `newfs -O 2ea` can create an extended-attribute UFS2 primary superblock and ordinary UFS2 backup superblocks. On a new, empty filesystem `fsck_ffs -F -f -n` then reports `ALTERNATE SUPERBLK(S) ARE INCORRECT` during phase 5. This can happen before the filesystem has been mounted or any packages installed.

The [installer build](../build/native/installer.py) extracts the formatter sources from the same SHA-512 checked NetBSD archives as sysinst. The [source adjustment](../build/native/formatter.py) sets the extended-attribute format marker in the output buffer for both the primary and every backup, respecting the requested byte order. It preserves the internal UFS2 geometry calculations and rejects unexpected source context.

The updated `/sbin/newfs` goes only into the read-only installer, with an entry in `INSTALL.SHA256`. The builder breaks the staging hard link to `mount_mfs` before replacing the formatter. The upstream base set stays intact. This change does not update the build host, the installed system's own formatter or existing filesystems.

## Reproduce with ordinary files

Use an ordinary account on NetBSD 11.1 amd64. These examples use fresh 128 MiB regular files under a private directory. Do not substitute a device. The second check may return status 2 with the stock formatter. Keep the complete output for review.

```sh
set -eu
umask 077
work=$(mktemp -d)
cd "$work"
for format in 2 2ea; do
    file="test-$format.ffs"
    /sbin/newfs -F -V0 -O "$format" -s 262144 "$file"
    /sbin/fsck_ffs -F -f -n "$file" || echo "fsck_ffs returned $?"
done
```

Every [native build](integrated.md) tests the newly compiled tool on four fresh files, covering ordinary UFS2 and UFS2 with extended attributes in both byte orders. It checks the primary format, inspects all alternate format markers and requires a successful read-only five-phase filesystem check. The media recovery tests also exercise rejection of a changed formatter.

Before release, install the resulting image to a fresh disconnected guest. Power it off completely and run the target checker against a separate copy of its root partition. Preserve the original and investigate any inconsistencies before considering repairs. The blank-file test cannot qualify a complete installation.
