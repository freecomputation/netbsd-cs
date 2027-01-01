#!/bin/sh
# Optional, substantially longer test. Keep an earlier rebuild-local.sh output.
set -eu
umask 077
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin LC_ALL=C TZ=UTC
[ "$#" = 1 ] && [ "$(id -u)" != 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
case "$1" in /*) ;; *) exit 2;; esac
case "$1" in *[!A-Za-z0-9._/+-]*) exit 2;; esac
base=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
cd "$base"
cksum -a SHA256 -c SHA256.inputs
out=$1/components
source=$1/source
[ ! -e "$out" ] && [ ! -L "$out" ] && [ -d "$source" ] || { echo 'Use the existing output of rebuild-local.sh with no components directory.' >&2; exit 2; }
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY
[ "$(git -C "$source" rev-parse HEAD)" = "$(cat REVISION)" ] && [ -z "$(git -C "$source" status --porcelain)" ] || exit 1
(cd seed && cksum -a SHA256 -c SHA256)
mkdir -m 700 "$out"
rebuild=$source/build/native/rebuild-tools.py
cache=$base/seed/cache
python3.13 -B "$rebuild" theseus "$cache" "$out/worker"
JOBS=2 python3.13 -B "$rebuild" kernels "$cache" "$out/wifi"
JOBS=1 sh codex-inputs/rebuild.sh "$out/port"
cmp "$out/worker/out/theseus-ccm" "$cache/tools/theseus-ccm"
for file in netbsd.mt7921u netbsd.mt7921u-probe; do cmp "$out/wifi/out/$file" "$cache/tools/$file"; done
cmp "$out/port/out/codex-media.tar.gz" "$cache/tools/codex-media.tar.gz"
echo 'All four compiled components match the saved image inputs.'
