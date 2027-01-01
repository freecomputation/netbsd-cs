#!/bin/sh
# Read-only checks using a preserved NetBSD-CS seed. Send output to a private location.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin LC_ALL=C TZ=UTC
umask 077
[ "$(uname -s)" = NetBSD ] && [ "$(id -u)" != 0 ] || { echo 'Run as an ordinary NetBSD user.' >&2; exit 2; }
case "$#:${2:-}" in 1:|2:--refresh) ;; *) echo 'Usage: sh recheck.sh SEED [--refresh]' >&2; exit 2;; esac
base=$(CDPATH= cd "$1" && pwd -P)
shift
work=$(mktemp -d /tmp/host-review.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 2' HUP INT TERM
cd "$work"
stop() { printf 'Incomplete check. %s\n' "$1" >&2; exit 2; }
cp "$base/audit/pkgsrc-security.gpg" .
[ "$(cksum -q -a SHA256 pkgsrc-security.gpg)" = f7f9bf30623bdc55f445e9704eb8b4460640e0c7a24892d28542c981971eab06 ] || stop 'Keyring mismatch.'
if [ "$#" = 1 ]; then
    curl -q --silent --show-error --fail --proto '=https' --proto-redir '=https' --location --max-time 120 --max-filesize 8388608 -o db.gz https://cdn.NetBSD.org/pub/NetBSD/packages/vulns/pkg-vulnerabilities.gz || stop 'Could not download advisory data.'
    (ulimit -f 65536; gzip -dc db.gz >pkg-vulnerabilities) || stop 'Unexpected compressed advisory data.'
else
    cp "$base/cache/audit/pkg-vulnerabilities" .
    [ "$(cksum -q -a SHA256 pkg-vulnerabilities)" = 5e2d34bf0f64f5abeabeb79db444c294959f2a4bdce0108ad27fa7fa323c9432 ] || stop 'Advisory snapshot mismatch.'
fi
printf 'GPG_KEYRING_PKGVULN=%s/pkgsrc-security.gpg\nPKGVULNDIR=%s\n' "$work" "$work" >pkg.conf
pkg_admin -C "$work/pkg.conf" check-pkg-vulnerabilities -s "$work/pkg-vulnerabilities" || stop 'Advisory signature check failed.'
stamp=$(awk '$2=="$NetBSD:" && $3=="pkg-vulnerabilities,v" && $5~/^[0-9][0-9][0-9][0-9]\/[0-9][0-9]\/[0-9][0-9]$/ {print $5;exit}' pkg-vulnerabilities)
[ -n "$stamp" ] && [ ! "$stamp" \< 2026/12/24 ] || stop 'Old or unrecognized advisory date.'
printf 'Date of signed package data %s. Compare this date with the latest NetBSD advisories.\n' "$stamp"
cksum -a SHA256 pkg-vulnerabilities
pkg_info -e '*' >before || stop 'Cannot list installed packages.'
sort before >installed
[ -s installed ] || stop 'Empty package list.'
code=0
pkg_admin -C "$work/pkg.conf" audit-batch -s installed >matches 2>errors || code=$?
if [ -s errors ]; then cat errors >&2; stop 'Package audit error.'; fi
awk 'NF<3 || $1!="Package"{exit 1}' matches || stop 'Unexpected package audit output.'
if [ -s matches ]; then [ "$code" = 1 ] || stop 'Unexpected audit result.'; else [ "$code" = 0 ] || stop 'Failed audit.'; fi
pkg_info -e '*' >after || stop 'Cannot recheck installed packages.'
sort after >compared
cmp -s installed compared || stop 'Installed package versions changed during the audit.'
awk 'END { print NR, "installed package versions" }' installed
cat matches
awk '{hits[$2]++}END{for(n in hits)print n,hits[n]}' matches | sort
awk '{hits[$2]=1}END{for(n in hits)k++;print k+0,"affected versions,",NR,"advisory matches"}' matches
review=$code
expect() {
    val=$(sysctl -n "$1") || stop "Cannot read $1"
    if [ "$val" = "$2" ]; then printf 'OK      %s\n' "$1";else printf 'REVIEW  %s is %s\n' "$1" "$val"; review=1;fi
}
level=$(sysctl -n kern.securelevel)
if [ "$level" -lt 1 ]; then printf 'REVIEW  kern.securelevel is %s\n' "$level"; review=1;else printf 'OK      kern.securelevel %s\n' "$level";fi
for flag in security.curtain security.pax.aslr.enabled security.pax.aslr.global security.pax.mprotect.enabled security.pax.mprotect.global; do expect "$flag" 1; done
for flag in kern.coredump.setid.dump net.inet.ip.forwarding net.inet6.ip6.forwarding; do expect "$flag" 0; done
for family in inet inet6; do
    netstat -an -f "$family" >sockets || stop 'Cannot read socket table.'
    count=$(awk '$1 ~ /^tcp/ && $NF=="LISTEN" && $4 !~ /^(127\.|::1\.)/ {n++} END {print n+0}' sockets)
    [ "$count" = 0 ] || review=1
    printf '%s visible TCP listeners outside loopback in %s\n' "$count" "$family"
done
printf 'Administrator checks of service configuration, entropy and the base release are still required.\n'
exit "$review"
