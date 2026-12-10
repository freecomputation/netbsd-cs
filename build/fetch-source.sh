#!/bin/sh
set -eu
[ "$#" -eq 1 ] || exit 2
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
mkdir "$1"
cd "$1"
for name in gnusrc.tgz sharesrc.tgz src.tgz syssrc.tgz xsrc.tgz; do
    curl -fL --proto '=https' --retry 3 -o "$name" "https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/source/sets/$name"
done
sha512sum -c "$root/build/source-sha512.txt"
for name in gnusrc.tgz sharesrc.tgz src.tgz syssrc.tgz xsrc.tgz; do
    tar -xzf "$name"
    rm "$name"
done
test -f usr/src/build.sh
test -d usr/xsrc
