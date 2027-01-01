#!/bin/sh
# In a disposable VM only. Restore each changed input even when the check fails.
. /mnt/guard.sh
before=$(packages)
work=$(mktemp -d /var/tmp/catalog-check.XXXXXXXX)
file=
restore() {
    if [ -n "$file" ]; then
        cp -p "$work/backup" "$file" || return 1
        cmp "$file" "$work/backup" || return 1
        file=
    fi
}
trap 'restore && rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
change() {
    [ -z "$file" ] && [ -f "$base/$1" ] && [ ! -L "$base/$1" ] || exit 1
    cp -p "$base/$1" "$work/backup"
    file=$base/$1
    printf 'changed for offline guest test\n' >>"$file"
}
reject() {
    expected=$1;shift
    if "$@" >"$work/result" 2>&1; then fail 'Changed input accepted.'; fi
    grep -Fq "$expected" "$work/result" || { tail -6 "$work/result";fail 'Unexpected reason for refusal'; }
    [ "$(packages)" = "$before" ] || fail 'Unexpected package change'
}
change SHA256
reject 'Catalog digest mismatch' csupdate offline
restore
change packages.builds
reject 'Catalog entry mismatch for packages.builds' csupdate offline builds
reject 'Catalog entry mismatch for packages.builds' csupdate offline programs
restore
csupdate offline builds
change profiles/workstation.audit
reject 'Catalog entry mismatch' csupdate offline find python313
reject 'Catalog entry mismatch' csupdate offline show workstation
reject 'Catalog entry mismatch' csupdate offline guide Python
restore
for entry in guide/inventory.tsv guide/index.html profiles/extended.list; do
    change "$entry"
    reject "Catalog entry mismatch for $entry" csupdate offline guide
    reject "Catalog entry mismatch for $entry" csupdate offline guide 'linear algebra'
    restore
done
echo 'Altered guide, profile and advisory metadata refused'
change audit/pkg-vulnerabilities
reject 'Catalog entry mismatch' csupdate security
restore
# Verify the installed package utility rejects an altered signed data file.
sed '1,/^$/!s/^a/qa-a/' "$base/audit/pkg-vulnerabilities" > "$work/changed"
if cmp -s "$work/changed" "$base/audit/pkg-vulnerabilities"; then fail 'Fixture unchanged';fi
if pkg_admin -C "$base/pkg_install.conf" check-pkg-vulnerabilities -s "$work/changed" >"$work/result" 2>&1; then fail 'Damaged signed database accepted';fi
pkg_admin -C "$base/pkg_install.conf" check-pkg-vulnerabilities -s "$base/audit/pkg-vulnerabilities"
first=$(head -1 "$base/profiles/workstation.list")
case "$first" in ''|*[!a-zA-Z0-9_.+-]*) exit 1;; esac
change "All/$first.tgz"
reject 'Integrity check failed for profiles/workstation.sha256' csupdate offline install workstation --accept-advisories
restore
[ ! -e "$state/lock" ] && [ ! -e "$state/workstation.lock" ]
csupdate offline verify
csupdate security >/dev/null
echo 'Changed catalog, guide, report, signed advisory database and package rejected and restored'
