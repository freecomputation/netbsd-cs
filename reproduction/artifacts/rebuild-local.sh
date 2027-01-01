#!/bin/sh
# NetBSD-CS 11.1 amd64. Restore only into a new directory and use no network.
set -eu
umask 077
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin LC_ALL=C TZ=UTC
if [ "$#" != 1 ] || [ "$(id -u)" = 0 ] || [ "$(uname -srm)" != 'NetBSD 11.1 amd64' ]; then
    echo 'Use sh rebuild-local.sh /absolute/new-output as a regular NetBSD 11.1 amd64 user.' >&2
    exit 2
fi
case "$1" in /*) ;; *) exit 2;; esac
case "$1" in *[!A-Za-z0-9._/+-]*) echo 'Choose a simple path without spaces.' >&2; exit 2;; esac
[ ! -e "$1" ] && [ ! -L "$1" ] || { echo 'Output already exists.' >&2; exit 2; }
base=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
cd "$base"
cksum -a SHA256 -c SHA256.inputs
for item in verification catalog review; do
    (cd "$item" && cksum -a SHA256 -c SHA256)
done
export PATH="$base/verification/bin:$PATH"
for tool in makefs fdisk disklabel installboot git python3.13 pkg_admin gpgv; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
clean() { env -i HOME=/nonexistent PATH="$PATH" LC_ALL=C TZ=UTC PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null "$@"; }
clean sh seed/rebuild.sh "$1"
revision=$(clean git -C "$1/source" rev-parse HEAD)
[ "$revision" = "$(cat REVISION)" ] || { echo 'Restored a different revision.' >&2; exit 1; }
(cd "$1/image" && cksum -a SHA256 -c SHA256)
clean python3.13 -B "$1/source/tests/inspect-catalog.py" "$1/image/offline.tar" "$revision"
clean python3.13 -B inventory.py "$1/image/offline" "$1/catalog"
diff -qr catalog "$1/catalog"
diff -qr "$1/image/offline/guide" "$1/catalog"
clean python3.13 -B review-software.py "$1/source" "$base/seed/cache" "$1/review"
diff -qr review "$1/review"
if [ -f "$base/SHA256.raw" ]; then
    (cd "$1/image" && cksum -a SHA256 -c "$base/SHA256.raw")
fi
printf 'Rebuilt and checked %s/image/netbsd-cs.img\n' "$1"
