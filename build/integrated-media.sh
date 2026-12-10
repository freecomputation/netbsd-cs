#!/bin/sh
set -eu
[ "$#" -eq 3 ] || { echo 'usage: integrated-media.sh source bundle new-output' >&2; exit 2; }
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
src=$(CDPATH= cd "$1" && pwd)
bundle=$(CDPATH= cd "$2" && pwd)
[ -f "$src/build.sh" ] && [ -s "$bundle/packages.lock" ] && [ -s "$bundle/SHA256" ] || exit 1
case "$src:$bundle:$3:$root" in *[[:space:]]*) echo 'Whitespace in build paths unsupported' >&2; exit 2;; esac
xsrc=$(CDPATH= cd "$src/../xsrc" && pwd)
size=${IMAGE_MB:-12288}
case "$size" in ''|*[!0-9]*) exit 2;; esac
[ "$size" -ge 4096 ] || exit 2
mkdir "$3"
out=$(CDPATH= cd "$3" && pwd)
python3 "$root/build/patch-sysinst.py" "$src"
# Keep local original and third-party metadata in the archive; checksum
# verification of individual packages happens inside the target system.
mkdir "$out/staging"
cp -R "$bundle/." "$out/staging/"
cp "$root/scripts/finish-install.sh" "$out/staging/"
cp -R "$root/config" "$root/research" "$out/staging/"
cp "$root/docs/assets/wallpaper.png" "$out/staging/wallpaper.png"
(cd "$out/staging"; tar -cf "$out/bundle.tar" .)
cd "$src"
./build.sh -U -u -x -X "$xsrc" -m amd64 -j "${JOBS:-2}" -O "$out/obj" -R "$out/release" -V INSTIMAGEMB="$size" tools release
[ -d "$out/release/amd64/binary/sets" ]
cp "$out/bundle.tar" "$out/release/amd64/netbsd-cs-bundle.tar"
./build.sh -U -u -x -X "$xsrc" -m amd64 -j "${JOBS:-2}" -O "$out/obj" -R "$out/release" -V INSTIMAGEMB="$size" install-image
find "$out/release" -name '*amd64-bios-install.img.gz' -print
echo 'Candidate only; execute all release gates before redistribution.'
