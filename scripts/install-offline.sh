#!/bin/sh
set -eu
[ "$#" -eq 1 ] || { echo 'usage: install-offline.sh --plan|--apply' >&2; exit 2; }
case "$1" in --plan|--apply) ;; *) exit 2;; esac
mode=$1
root=$(CDPATH= cd "$(dirname "$0")" && pwd)
[ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] || exit 1
case "$(uname -r)" in 11.1|11.1_*) ;; *) exit 1;; esac
export LC_ALL=C
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT HUP INT TERM
(cd "$root"; for p in All/*.tgz packages.lock install-offline.sh workspace.sh LICENSE repository.txt build-host.txt; do cksum -a SHA256 "$p" || exit 1; done) > "$tmp"
cmp "$tmp" "$root/SHA256" || { echo 'Bundle checksum mismatch' >&2; exit 1; }
set --
while IFS= read -r p; do
    case "$p" in ''|*[!A-Za-z0-9._+-]*) exit 1;; esac
    [ -f "$root/All/$p.tgz" ] || exit 1
    set -- "$@" "$root/All/$p.tgz"
done < "$root/packages.lock"
[ "$#" -gt 0 ]
if [ "$mode" = --plan ]; then printf '%s\n' "$@"; exit 0; fi
[ "$(id -u)" = 0 ] || exit 1
printf 'Install local packages? Type yes: '
read -r answer
[ "$answer" = yes ] || exit 1
export PKG_PATH="$root/All"
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin
pkg_add "$@"
pkg_info -a
