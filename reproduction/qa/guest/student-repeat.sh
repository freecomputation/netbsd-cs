#!/bin/sh
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin LC_ALL=C
[ "$(id -un)" = student ] && [ "$(cat /mnt/QA_ID)" = netbsd-cs-disconnected-qa ] || exit 2
rev=$(cat /mnt/revision)
hash=$(awk '$1=="SHA256" && $2=="(netbsd-cs.img)" {print $4}' /mnt/raw.SHA256)
[ "${#rev}" = 40 ] && [ "${#hash}" = 64 ]
script=/usr/local/share/netbsd-cs/offline/dist/build/native/repeat.sh
mountpoint=/var/tmp/installer-test
out=$HOME/rebuild
[ ! -e "$out" ] && [ ! -L "$out" ]
if command -v python3.13 || command -v gpgv; then exit 1; fi
check=$(mktemp -d "$HOME/qa.XXXXXXXX")
trap 'rm -rf "$check"' EXIT
trap 'exit 1' HUP INT TERM
if sh "$script" "$mountpoint" "$out" "$rev" "$hash" >"$check/refusal" 2>&1; then exit 1; fi
grep -q 'Stopped before extraction' "$check/refusal"
[ "$(grep -c '^Package ' "$check/refusal")" -eq 5 ]
[ ! -e "$out" ]
echo 'Temporary build tools refused before extraction without explicit advisory review'
sh "$script" "$mountpoint" "$out" "$rev" "$hash" --accept-advisories
if command -v python3.13 || command -v gpgv; then exit 1; fi
test -z "$(find "$out" -maxdepth 1 -name 'tools.*' -print)"
source=$out/inputs/source
test -z "$(git -C "$source" status --porcelain)"
test "$rev" = "$(git -C "$source" rev-parse HEAD)"
test "$(git -C "$source" rev-list --count HEAD)" = 1
test -z "$(git -C "$source" remote)"
git -C "$source" fsck --full
cmp "$out/image/SHA256" /mnt/raw.SHA256
cmp "$mountpoint/etc/netbsd-cs/INSTALL.SHA256" "$out/image/root/etc/netbsd-cs/INSTALL.SHA256"
printf 'Unprivileged disconnected rebuild matched %s using the read-only installer\n' "$hash"
