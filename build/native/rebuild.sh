#!/bin/sh
# Included at the top level of a local preservation copy.
set -eu
[ "$#" = 1 ] && [ "$(id -u)" != 0 ] || { echo 'Usage as ordinary user: sh rebuild.sh NEW_DIRECTORY' >&2; exit 2; }
case "$1" in ''|-*|*[!A-Za-z0-9_+./-]*) exit 2;; esac
root=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
mkdir -m 700 "$1"
work=$(CDPATH= cd "$1" && pwd -P)
cd "$root"
cksum -a SHA256 -c SHA256
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
git clone --quiet "$root/netbsd-cs.bundle" "$work/source"
exec python3.13 -B "$work/source/build/native/workstation.py" build "$root/cache" "$work/image"
