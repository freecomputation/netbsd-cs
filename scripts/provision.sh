#!/bin/sh
set -eu
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
mode=${1:---plan}
case "$mode" in --plan|--apply) ;; *) echo 'usage: provision.sh [--plan|--apply]' >&2; exit 2;; esac
set -- $(awk '!/^#/ && NF {print $1}' "$root/packages/core.txt")
if [ "$mode" = --plan ]; then
    printf 'Candidate packages:\n'
    printf '  %s\n' "$@"
    exit 0
fi
[ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] || { echo 'NetBSD amd64 required' >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo 'Run as root after review' >&2; exit 1; }
case "$(uname -r)" in 11.1|11.1_*) ;; *) echo 'This profile targets NetBSD 11.1' >&2; exit 1;; esac
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin
if ! command -v pkgin >/dev/null 2>&1; then
    export PKG_PATH="${PKG_PATH:-https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/amd64/11.1/All}"
    pkg_add pkgin
fi
pkgin update
# Do not accept changes automatically: pkgin presents its own confirmation.
pkgin install "$@"
