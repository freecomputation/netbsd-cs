#!/bin/sh
# Run from a reviewed Git checkout. No disk, bootloader or firmware changes.
set -eu
root=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
case "${1:---plan}" in
    --plan) echo 'NetBSD-CS Git installation plan'; sh "$root/scripts/provision.sh" --plan
        echo 'Install versioned tools, templates and labs. Preserve existing user files.'; exit 0;;
    --user) exec sh "$root/libexec/cs-user" "$root";;
    --apply) ;;
    *) echo 'usage: sh install.sh [--plan|--apply|--user]' >&2; exit 2;;
esac
[ "$#" -eq 1 ] || exit 2
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin
[ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] && [ "$(id -u)" = 0 ] || { echo 'Apply requires root on NetBSD 11.1 amd64.' >&2; exit 1; }
command -v git >/dev/null || { echo 'Install Git from the matching pkgsrc repository first.' >&2; exit 1; }
# Start in a separately reviewed administrative clone. Never bypass Git ownership checks.
trusted_dir() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ "$(stat -f %u "$1")" = 0 ] || return 1
    case "$(stat -f %Lp "$1")" in ''|*[2367][0-7]|*[2367]) return 1;; esac
}
parent=$root
while [ "$parent" != / ]; do
    trusted_dir "$parent" || { echo 'Use a root-owned checkout under a protected directory.' >&2; exit 1; }
    parent=$(dirname "$parent")
done
trusted_dir "$root/.git" || exit 1
clean_git() {
    env -i HOME=/root PATH="$PATH" LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
        GIT_TERMINAL_PROMPT=0 git -c core.fsmonitor=false -C "$root" "$@"
}
[ "$(clean_git rev-parse --show-toplevel)" = "$root" ] || exit 1
changes=$(clean_git status --porcelain)
[ -z "$changes" ] || { echo 'Review a clean checkout before applying.' >&2; exit 1; }
rev=$(clean_git rev-parse --verify HEAD)
printf 'Install reviewed revision %s as root? Type yes to proceed. ' "$rev"
read -r answer
[ "$answer" = yes ] || exit 1
umask 077
tmp=$(mktemp -d /var/tmp/netbsd-cs.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$tmp/source"
clean_git archive --format=tar "$rev" > "$tmp/source.tar"
tar -xf "$tmp/source.tar" -C "$tmp/source"
env -i HOME=/root PATH="$PATH" LC_ALL=C TERM="${TERM:-dumb}" /bin/sh "$tmp/source/libexec/cs-deploy" "$tmp/source" "$rev" online
echo 'Now run csupdate init from your normal user account.'
