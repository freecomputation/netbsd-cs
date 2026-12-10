#!/bin/sh
# Only run in the disposable NetBSD CI VM.
set -eu
[ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] && [ "$(id -u)" = 0 ] || exit 1
case "$(uname -r)" in 11.1|11.1_*) ;; *) exit 1;; esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
url=https://cdn.NetBSD.org/pub/NetBSD/NetBSD-11.1/amd64/binary/sets
ftp -o SHA512 "$url/SHA512"
for set in xbase xcomp xetc xfont xserver comp; do
    # NetBSD release sets may be gzip or xz archives.
    name=$(awk -v s="$set" '$1=="SHA512" && ($2=="("s".tgz)" || $2=="("s".tar.xz)") {gsub(/[()]/,"",$2); print $2}' SHA512)
    [ -n "$name" ] || { echo "Missing checksum for $set" >&2; exit 1; }
    hash=$(awk -v n="($name)" '$1=="SHA512" && $2==n {print $4}' SHA512)
    [ "${#hash}" -eq 128 ] || exit 1
    ftp -o "$name" "$url/$name"
    [ "$(cksum -a SHA512 -q "$name")" = "$hash" ] || { echo "Checksum mismatch: $name" >&2; exit 1; }
    tar -xpf "$name" -C /
    rm "$name"
done
test -e /usr/X11R7/lib/libX11.so.7
test -e /usr/X11R7/lib/libpciaccess.so.0
export PKG_PATH=https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All
command -v pkgin >/dev/null || pkg_add pkgin
