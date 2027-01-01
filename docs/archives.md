# Rebuild the package index

Use the [native instructions](integrated.md) with a fresh cache. The acquisition step reads [792 names and sizes](../packages/archives.txt), totaling 2,979,589,604 bytes across eight profiles. The package archives and advisory lock match the original workstation candidate. The 46-package foundation remains the default.

The NetBSD mirror removed 213 unrelated records between two observations. That changed the digest of the full quarterly package summary. The new build can reconstruct all selected records directly from local package files.

1. Verify the download list and sizes, then the [aggregate SHA-256 lock](../build/native/pkgsrc.sha256) over all archive hashes in package name order.
2. Run NetBSD 11.1 `/usr/sbin/pkg_info -X` on the checked files. This reads metadata without installing the packages.
3. Compress the concatenated records with Python 3.13 `bz2` at level 9. Verify the [summary pin](../build/native/registry.py) before making the new index available.
4. Resolve every profile again. Check the package lock, dependencies, conflicts and advisory records during verification and assembly.

The uncompressed result is 1,716,162 bytes. Its SHA-256 is `419cbe055483f5e7b66306b48a6a88537eccab81c9cb7a9b31ca0e908b98aea3`. The 177,610-byte `pkg_summary.bz2` has SHA-256 `995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4`.

To exercise the index step alone, make an independent copy of the saved package files as an ordinary NetBSD user. Run from the checkout root. Keep this directory private and quiescent throughout the check.

```sh
set -eu
umask 077
saved=/absolute/path/to/seed/cache
scratch=$(mktemp -d "$PWD/../index.XXXXXXXX")
cp "$saved"/pkg/*.tgz "$scratch/"
python3.13 -IBS - "$scratch" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, str(Path('build/native').resolve()))
import package_index, registry
directory = Path(sys.argv[1]).resolve()
package_index.create(directory)
profiles, chosen = registry.resolve(directory/'pkg_summary.bz2')
assert set(chosen) == package_index.archives().keys()
print(len(chosen), 'packages in', len(profiles), 'profiles')
PY
cksum -a SHA256 "$scratch/pkg_summary.bz2"
```

Keep the original full summary with its original image and source revision. Never edit a saved seed in place. The new index removes a dependency on unrelated packages. Retain the complete new cache as well. Git cannot replace missing package archives, release sets, books, compiler inputs or signed advisories.

## Distinguish builds with the same version

The builder hashes `+CONTENTS`, `+BUILD_INFO` and `+BUILD_VERSION` from each verified archive. `packages.builds` is covered by the catalog manifest. An offline install compares registrations for already installed packages in the requested profile before `pkg_add` and checks the full selection before recording a profile lock. A different build requires review even if the name and version match. A failure after `pkg_add` can leave partially installed packages. Inspect the error and restore the previous test disk before retrying.

```sh
python3.13 -IBS tests/package-builds.py
# On a guest installed from this revision
csupdate offline builds
csupdate offline programs
csupdate security
```

`csupdate offline builds` checks all locked profiles, directory and metadata ownership, file types, modes and registration digests. It uses NetBSD `mtree` in physical, read-only mode and treats output about missing files as failure even when `mtree` exits successfully. The check expects the stock `/usr/pkg/pkgdb` layout. A changed registration after an intentional online update needs reconciliation with a newly reviewed catalog. Avoid forcing a downgrade.

The registration check excludes program contents, extra installed software and local configuration. Use `pkg_admin check` and independent copies of the matching archives for broader checks. A local check cannot establish that the running system is trustworthy.

## Check programs with PaX exceptions

`csupdate offline programs` repeats the registration check, then checks installed files from seven packages with explicit PaX exceptions. The full selection has 96 such files. All 96 disable mprotect restrictions and three also disable ASLR. The command checks ownership, permissions and physical paths under `/usr/pkg`, compares grouped SHA-256 digests against the reviewed archives, and reads the embedded flags using `paxctl`. It runs as an ordinary user and never launches a checked binary. A match confirms the expected exceptions. It leaves the protection settings unchanged.

A different digest or setting requires investigation. Review intentional updates and installation hooks before deciding whether to replace software. To independently check the groups, use the verified review directory containing `seed/packages.sha256`, `seed/cache/pkg` and `validation/program-settings.tsv`.

```sh
python3.13 -IBS tests/program-check.py
python3.13 -IBS tests/protected-programs.py /absolute/path/to/review
```

## Review changes made during installation

Run `csupdate security` on the local root console. After checking registrations it looks for set-user-ID and set-group-ID regular files under `/usr/pkg` without following symbolic links. The foundation expects none. The `dbus-1.16.6nb2` installation hook gives its launch helper mode `4511` with owner `root` and group `dbus`. When a locked profile includes it, the check requires exactly that file, its full mode, one link and the archive's SHA-256. It never executes the helper. Extra set-ID files, missing expected files or incomplete traversal require review. The check leaves files and services unchanged. Local additions can also trigger this warning.

OCaml Findlib hooks register library directories in `/usr/pkg/lib/ocaml/ld.conf`. This produces a checksum warning in `pkg_admin check` after installing the language tools. Verify the exact paths, contents, ownership and modes against the hooks in the selected archives. Keep investigating any additional warnings. Do not overwrite the package records to silence the diagnostic.
