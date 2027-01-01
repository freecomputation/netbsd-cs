#!/bin/sh
# Run on the first cold boot of a fresh foundation installation, before upgrades.
# Does not install packages, configure networking or need administrator access.
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin LC_ALL=C
base=/usr/local/share/netbsd-cs/offline
state=/var/db/netbsd-cs
fail() { echo "$*" >&2; exit 1; }
[ "$#" = 0 ] && [ "$(id -u)" != 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || fail 'Run as the new ordinary user on NetBSD 11.1 amd64.'
[ -f "$state/foundation.lock" ] && [ ! -e "$state/workstation.lock" ] || fail 'Expected the foundation profile.'
[ -s "$HOME/START-HERE.txt" ] && [ -d "$HOME/computation/algorithms" ] || fail 'Missing first-session files.'
for entry in "$state" "$state/current" "$state/revisions" "$state/catalog.sha256" "$state/foundation.lock" /usr/local/bin/csupdate "$base" "$base/All" "$base/SHA256" "$base/guide" "$base/guide/inventory.tsv" /boot.cfg; do
    [ -r "$entry" ] && [ ! -L "$entry" ] && [ ! -w "$entry" ] && [ "$(stat -f %u "$entry")" = 0 ] || fail "Check ownership and access for $entry"
done
grep -Fxq 'default=1' /boot.cfg && grep -Fq 'menu=Boot with BIOS framebuffer for X11' /boot.cfg || fail 'Check the BIOS menu on the installed system.'
cmp "$base/REVISION" "$state/current"
cmp "$base/profiles/foundation.list" "$state/foundation.lock"
work=$(mktemp -d /tmp/netbsd-cs-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
pkg_info -e '*' >"$work/installed"
sort "$work/installed" >"$work/actual"
sort "$state/foundation.lock" >"$work/expected"
cmp "$work/actual" "$work/expected"
printf 'Sorted package list SHA256 %s\n' "$(cksum -q -a SHA256 "$work/actual")"
csupdate status
csupdate doctor
csupdate security
csupdate verify-base --quick
csupdate offline
csupdate offline guide 'linear algebra' >"$work/search"
grep -iq '^blas-' "$work/search" && grep -iq '^lapack-' "$work/search" || fail 'Missing numerical packages in guide.'
csupdate offline guide / >"$work/guide"
[ "$(grep -c '^   Profiles ' "$work/guide")" = "$(awk 'END {print NR-1}' "$base/packages.tsv")" ] || fail 'Incomplete subject guide.'
[ "$(grep -Fc '[package advisory]' "$work/guide")" = "$(awk '$1=="Package" {seen[$2]=1} END {for (k in seen) n++; print n+0}' "$base"/profiles/*.audit)" ] || fail 'Inconsistent guide warnings.'
(cd "$base/books" && cksum -a SHA256 -c SHA256 >/dev/null)
for entry in start labs guide handbook software projects books unix cwork apue; do
    csupdate read "$entry" >"$work/text"
    [ -s "$work/text" ] || fail "Empty text for $entry"
    case "$entry" in
        unix) cmp "$work/text" "$base/books/unix2/UNIX.txt";;
        cwork) cmp "$work/text" "$base/books/workbench/C-at-Work.txt";;
        apue) cmp "$work/text" "$base/books/apue/docs/GUIDE.txt";;
    esac
done
csupdate lab --extra >"$work/extras"
grep -Fq 'languages profile' "$work/extras" && grep -Fq 'workstation profile' "$work/extras" || fail 'Missing extra courses.'
csupdate lab --list >"$work/labs"
[ "$(awk 'END {print NR}' "$work/labs")" = 22 ] || fail 'Unexpected experiment count.'
csupdate lab >"$work/results" || { cat "$work/results"; exit 1; }
cat "$work/results"
grep -Fq '20 passed, 0 failed, 0 missing tools' "$work/results" || fail 'Incomplete foundation experiments.'
echo 'First-boot foundation checks passed.'
