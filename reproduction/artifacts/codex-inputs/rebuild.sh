#!/bin/sh
# Restore the preserved port and build its optional archive without any downloads.
set -eu
[ "$#" = 1 ] && [ "$(id -u)" != 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
case "$1" in /*) ;; *) echo 'Use an absolute path to a new directory.' >&2; exit 2;; esac
case "$1" in *[!a-zA-Z0-9._/+-]*) exit 2;; esac
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin TZ=UTC LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null PYTHONDONTWRITEBYTECODE=1
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY MAKEFLAGS MFLAGS CARGO_ENCODED_RUSTFLAGS RUSTC_WRAPPER
umask 077
cd "$(dirname "$0")"
cksum -a SHA256 -c SHA256
mkdir -m 700 "$1"
git clone --quiet "$PWD/port.bundle" "$1"
[ "$(git -C "$1" rev-parse HEAD)" = "$(cat REVISION)" ]
mkdir "$1/work"
tar -xf work.tar -C "$1/work"
cd "$1"
export JOBS=${JOBS:-1}
sh tools/rebuild-media.sh
cksum -a SHA256 work/target/release/codex out/codex-media.tar.gz
