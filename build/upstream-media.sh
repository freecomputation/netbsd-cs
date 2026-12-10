#!/bin/sh
# Builds stock upstream media, not a customized NetBSD-CS image.
set -eu
[ "$#" -eq 2 ] || { echo 'usage: upstream-media.sh /path/to/netbsd-src /absolute/output-dir' >&2; exit 2; }
src=$(CDPATH= cd "$1" && pwd)
mkdir -p "$2"
out=$(CDPATH= cd "$2" && pwd)
[ -f "$src/build.sh" ] || { echo 'Missing NetBSD source tree' >&2; exit 1; }
cd "$src"
for target in tools release install-image iso-image; do
    ./build.sh -U -u -m amd64 -j "${JOBS:-2}" -O "$out/obj" -R "$out/release" "$target"
done
