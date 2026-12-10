#!/bin/sh
# Run from a reviewed Git checkout. No disk, bootloader or firmware changes.
set -eu
root=$(CDPATH= cd "$(dirname "$0")" && pwd)
case "${1:---plan}" in
    --plan) echo 'NetBSD-CS Git installation plan'; sh "$root/scripts/provision.sh" --plan
        echo 'Install versioned tools, templates and labs; preserve existing user files.'; exit 0;;
    --user) exec sh "$root/libexec/cs-user" "$root";;
    --apply) ;;
    *) echo 'usage: sh install.sh [--plan|--apply|--user]' >&2; exit 2;;
esac
[ "$#" -eq 1 ] || exit 2
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin
[ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] && [ "$(id -u)" = 0 ] || { echo 'Apply requires root on NetBSD amd64.' >&2; exit 1; }
case "$(uname -r)" in 11.1|11.1_*) ;; *) echo 'NetBSD 11.1 required for this profile.' >&2; exit 1;; esac
command -v git >/dev/null || { echo 'Install git from the official matching pkgsrc repository first.' >&2; exit 1; }
rev=$(git -c safe.directory="$root" -C "$root" rev-parse --verify HEAD)
printf 'Install reviewed revision %s as root? Type yes: ' "$rev"
read -r answer
[ "$answer" = yes ] || exit 1
umask 077
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$tmp/source"
git -c safe.directory="$root" -C "$root" archive --format=tar "$rev" > "$tmp/source.tar"
tar -xf "$tmp/source.tar" -C "$tmp/source"
sh "$tmp/source/libexec/cs-deploy" "$tmp/source" "$rev" online
echo 'Now run csupdate init from your normal user account.'
