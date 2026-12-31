#!/bin/sh
set -eu
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
mode=${1:---plan}
case "$mode" in --plan|--apply) ;; *) echo 'usage: provision.sh [--plan|--apply]' >&2; exit 2;; esac
set -f
set -- $(awk '!/^#/ && NF {print $1}' "$root/packages/core.txt")
[ "$#" -gt 0 ] || exit 1
for name do case "$name" in ''|*[!A-Za-z0-9._+-]*) exit 1;; esac; done
printf 'Required package stems\n%s\n' "$*"
[ "$mode" = --apply ] || exit 0
[ "$(id -u)" = 0 ] && [ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] || exit 1
case "$(uname -r)" in 11.1|11.1_*) ;; *) exit 1;; esac
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin
if ! command -v pkgin >/dev/null 2>&1; then
    PKG_PATH=https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All pkg_add pkgin
fi
pkgin update
pkgin install "$@"
