#!/bin/sh
set -eu
umask 022
export PATH=/usr/bin:/usr/sbin:/bin:/sbin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin LC_ALL=C
unset CDPATH ENV PKG_DBDIR PKG_PATH PKG_INSTALL_CONF
fail() { echo "$*" >&2; exit 1; }
cd "$(dirname "$0")"
case "$(uname -s)-$(uname -r)-$(uname -m)" in
 NetBSD-11.1-amd64|NetBSD-11.1_*-amd64) ;;
 *) fail "Requires NetBSD 11.1 amd64" ;;
esac
mode=${1:-install}
profile=${2:-core}
case "$profile" in
 core) list=core.lock; commands="gmake bash tmux sqlite3 pkg-config" ;;
 full) list=packages.lock; commands="git emacs gmake cmake nasm bash tmux python3.13 pkgin sqlite3 pkg-config" ;;
 *) fail 'Choose core or full' ;;
esac
case "$mode" in install|plan|audit|upgrade|check) ;; *) fail "Use plan, install, audit, upgrade or check";; esac
case "$PWD" in *[!A-Za-z0-9_./-]*) fail "Extract to a simple path without spaces";; esac
tmp=$(mktemp -d /tmp/apue.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
[ -z "$(find . -type l -print)" ] || fail 'Unexpected symbolic link'
find . -type f ! -path ./SHA512 | sort >"$tmp/files"
while IFS= read -r f; do cksum -a SHA512 "$f" || exit 1; done <"$tmp/files" >"$tmp/hashes"
cmp SHA512 "$tmp/hashes" || fail 'Integrity check failed. Do not install.'
echo 'Verified local files.'
printf 'PKGVULNDIR=%s\n' "$PWD" >"$tmp/audit.conf"
pkg_admin check-pkg-vulnerabilities pkg-vulnerabilities
if [ "$mode" = audit ]; then
    cat snapshot.txt
    pkg_admin -C "$tmp/audit.conf" audit
    exit
fi
for cmd in cc make gdb ktrace kdump man; do
    command -v "$cmd" >/dev/null || fail "Missing $cmd. Install the NetBSD development and manual sets."
done
test -f /usr/include/stdio.h && test -d /usr/X11R7/lib || fail 'Requires full installation including comp and X11'
export PKG_PATH="$PWD/All"
if [ "$profile" = core ]; then
    mkdir "$tmp/core"
    while read -r p; do ln -s "$PWD/All/$p.tgz" "$tmp/core/$p.tgz"; done <core.lock
    export PKG_PATH="$tmp/core"
fi
pkg_info -e '*' >"$tmp/before" || [ -z "$(pkg_info -a)" ]
: >"$tmp/conflicts"
: >"$tmp/change"
while read -r p; do
    case "$p" in ''|*[!A-Za-z0-9._+-]*) fail 'Malformed package name';; esac
    [ -s "All/$p.tgz" ] || fail "Missing $p"
    grep -Fxq "$p" "$tmp/before" && continue
    stem=${p%-*}
    old=$(pkg_info -e "$stem-[0-9]*" 2>/dev/null || :)
    if [ -n "$old" ]; then
        echo "$old -> $p"
        if ! pkg_admin pmatch "$stem>${old##*-}" "$p"; then
            fail "Refusing possible downgrade of $old"
        fi
        echo "$p" >>"$tmp/conflicts"
    fi
    echo "$p" >>"$tmp/change"
done <"$list"
echo "Packages to add or update: $(wc -l <"$tmp/change")"
cat "$tmp/change"
cat snapshot.txt
if [ "$mode" = plan ]; then
    df -h /usr /var
    echo 'Package advisory results follow'
    pkg_admin -C "$tmp/audit.conf" audit-batch "$list"
    exit
fi
if [ "$mode" != check ]; then
    [ "$(id -u)" = 0 ] || fail 'Run install as root from a verified root-owned extraction.'
    if [ -s "$tmp/conflicts" ] && [ "$mode" != upgrade ]; then
        fail 'Existing package versions differ. Review plan and back up before using upgrade.'
    fi
    state=/var/db/apue-usb
    mkdir -p "$state"
    if [ -s "$tmp/change" ]; then
        if ! pkg_admin -C "$tmp/audit.conf" audit-batch "$list" >"$tmp/result" 2>&1; then
            cat "$tmp/result"
            [ "$profile" = full ] && cmp "$tmp/result" docs/advisories.txt || fail "Unexpected advisory or audit error"
            echo 'Known security advisories affect full. Use core for the audited subset.'
            printf 'To accept these risks for offline use type offline-risk: '
            read -r answer
            [ "$answer" = offline-risk ] || exit 1
        fi
        printf 'Apply the listed local packages? Type yes to proceed: '
        read -r answer
        [ "$answer" = yes ] || exit 1
        record=$(mktemp -d "$state/run.XXXXXXXX")
        cp "$tmp/before" "$record/before"
        cp "$list" "$record/target"
        echo "Inventory saved in $record"
        set --
        while read -r p; do set -- "$@" "$PWD/All/$p.tgz"; done <"$tmp/change"
        if [ "$mode" = upgrade ]; then pkg_add -u "$@"; else pkg_add "$@"; fi
        pkg_info -e '*' >"$record/after"
    fi
fi
pkg_info -e '*' >"$tmp/now"
while read -r p; do grep -Fxq "$p" "$tmp/now" || fail "Not installed: $p"; done <"$list"
for cmd in $commands; do
    [ -x "/usr/pkg/bin/$cmd" ] || [ -x "/usr/pkg/sbin/$cmd" ] || fail "Missing $cmd"
done
if [ "$mode" != check ]; then
    dest=/usr/local/share/apue-$(cat version.txt)
    if [ ! -e "$dest" ]; then
        mkdir -p /usr/local/share
        stage=$(mktemp -d /usr/local/share/.apue.XXXXXXXX)
        cp -R labs docs "$stage/"
        cp start.sh "$stage/"
        chmod -R a+rX "$stage"
        mv "$stage" "$dest"
    fi
    diff -r labs "$dest/labs"
    diff -r docs "$dest/docs"
    cmp start.sh "$dest/start.sh"
    echo "As your ordinary user run: sh $dest/start.sh"
fi
echo 'Package checks passed. TWM and login settings unchanged.'
