# Read-only checks for a NetBSD build host

Use an ordinary NetBSD 11.1 amd64 account. Keep results outside the checkout. Installed versions, reverse dependencies and file paths describe the individual machine. Do not commit them. These checks make no package, kernel or service changes.

## Check advisories and policy

Use a verified NetBSD-CS `seed` with `audit/pkgsrc-security.gpg` and `cache/audit/pkg-vulnerabilities`. Verify the key independently against the [NetBSD security team](https://www.netbsd.org/support/security/). The frozen database uses a legacy SHA-1 signature. `--refresh` downloads the current advisory file over HTTPS into a temporary directory and checks its signature. Always check the printed date.

```sh
umask 077
seed=/absolute/path/to/seed
local=$(mktemp -d "$PWD/../private.XXXXXXXX")
tools=reproduction/host
status=0
sh "$tools/recheck.sh" "$seed" --refresh >"$local/review" || status=$?
cat "$local/review"
if [ "$status" -le 1 ]; then
    awk '/^Package /' "$local/review" >"$local/matches"
    python3.13 -IBS "$tools/impact.py" "$local/matches" >"$local/impact.tsv"
fi
```

Omit `--refresh` to repeat the original audit offline. Exit 0 means no review items were reported. Exit 1 calls for review. Investigate errors or incomplete output before relying on the result. A package match needs an assessment of the actual build and its use. The socket check covers visible TCP listeners. An administrator should also review startup settings, entropy, UDP, the firewall and the running kernel.

## Check the selected kernel

```sh
python3.13 -IBS reproduction/host/test-kernel.py
python3.13 -IBS reproduction/host/kernel.py
```

The default expects the original 11.1 amd64 GENERIC kernel. The [checker](kernel.py) verifies `/netbsd` and the file named by `machdep.booted_kernel`. It checks ownership, modes, SHA-256 and whether the selected file contains the running version string. It requires securelevel one or higher for a clean result. Exit 1 requires investigation. Read the output to distinguish a policy warning from a file mismatch or incomplete check.

Use `--expect station` or `--expect probe` for the [native image kernels](../../build/native/components.txt). For another reviewed build, supply its independently verified SHA-256 with `--expect`. Add `--firmware` to compare both installed [MT7921U firmware files and the license](https://github.com/freecomputation/mt7921u/tree/6bd079a9d8b140c1c8ce61263ffe531ca812231c/firmware).

This read-only check covers regular files with simple boot paths. A file can change after boot. Matching the version string cannot authenticate running memory, loaded modules or device state. Keep a verified recovery option and a local console before changing any boot or security settings.

## Compare static files with archived package builds

`pkg_admin check` checks the installed database. For independent evidence, use saved binary packages and an independently checked copy of NetBSD's [2026Q4 SHA512.bz2](https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.0_2026Q4/SHA512.bz2). The program pins the original index bytes. These quarterly checksum lists have no verified publisher signature. Keep any replacement sources under separate review.

```sh
python3.13 -IBS "$tools/test-archives.py"
python3.13 -IBS "$tools/check-archives.py" --write "$local/reference" \
    --index /absolute/path/to/SHA512.bz2 --archives "$seed/cache/pkg" --rate 8
```

Supply `--archives DIR` more than once for additional directories of current packages. Every installed version needs exactly one matching file. A previous build of the same version can have different contents. For those versions only, add `--previous DIR` with the selected earlier archives and the [2026Q3 SHA512.bz2](https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.0_2026Q3/SHA512.bz2). These files take precedence. Keep the printed manifest digest separately.

```sh
pin=replace_with_the_independently_saved_manifest_digest
python3.13 -IBS "$tools/check-archives.py" --compare "$local/reference" --pin "$pin" --rate 8
```

The checker compares the installed selection before and after reading. It verifies three package metadata files, root ownership, parent directory safety, regular file modes, sizes, contents and link targets. It never follows package links or runs package hooks. Exit 0 covers all selected paths, 1 indicates differences and 2 indicates an incomplete check. Root-only files require a separate administrator review. Coverage excludes local configuration, unlisted files, directories outside the static prefix selection, running code and the base system. See the [base system checks](../../docs/base-check.md).
