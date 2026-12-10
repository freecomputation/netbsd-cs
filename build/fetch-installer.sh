#!/bin/sh
set -eu
[ "$#" -eq 2 ] || { echo 'usage: fetch-installer.sh trusted-sha256 new-output-directory' >&2; exit 2; }
hash=$1
case "$hash" in *[!0-9a-fA-F]*|'') exit 2;; esac
[ "${#hash}" -eq 64 ] || exit 2
mkdir "$2"
cd "$2"
name=NetBSD-11.1-amd64-bios-install.img.gz
curl --fail --location --proto '=https' --retry 3 -o "$name.part" "https://cdn.netbsd.org/pub/NetBSD/images/11.1/$name"
printf '%s  %s\n' "$hash" "$name.part" | sha256sum -c -
mv "$name.part" "$name"
gzip -dk "$name"
echo "Verified upstream image: $PWD/${name%.gz}"
