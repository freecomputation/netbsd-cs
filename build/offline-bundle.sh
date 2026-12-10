#!/bin/sh
# Run only in a disposable clean NetBSD VM.
set -eu
umask 022
[ "$#" -eq 2 ] && [ "$1" = --disposable-vm ] || { echo 'usage: offline-bundle.sh --disposable-vm /absolute/new-directory' >&2; exit 2; }
case "$2" in /*) ;; *) exit 2;; esac
[ "$(uname -s)" = NetBSD ] && [ "$(uname -m)" = amd64 ] && [ "$(id -u)" = 0 ] || exit 1
case "$(uname -r)" in 11.1|11.1_*) ;; *) exit 1;; esac
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin
command -v pkgin >/dev/null
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
out=$2
mkdir "$out"
mkdir "$out/All"
repo=${PKG_REPOSITORY:-https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All}
case "$repo" in https://*) ;; *) exit 1;; esac
repo=${repo%/}
printf '%s\n' "$repo" > /usr/pkg/etc/pkgin/repositories.conf
pkgin update
set -- $(awk '!/^#/ && NF {print $1}' "$root/packages/core.txt")
pkgin -y install "$@"
# Explicitly verify every requested stem resolved; a partial install is not a bundle.
for stem do pkg_info -e "$stem-[0-9]*" >/dev/null || exit 1; done
# Resolve only the required closure, not unrelated preinstalled CI utilities.
# pkg_info -n emits dependency patterns; match each against the installed DB.
queue="$out/queue"
: > "$queue"
for stem do pkg_info -e "$stem-[0-9]*" >> "$queue"; done
: > "$out/packages.lock"
while [ -s "$queue" ]; do
    p=$(sed -n '1p' "$queue")
    sed '1d' "$queue" > "$queue.next"
    mv "$queue.next" "$queue"
    case "$p" in ''|*[!A-Za-z0-9._+-]*) exit 1;; esac
    if grep -Fxq "$p" "$out/packages.lock"; then continue; fi
    printf '%s\n' "$p" >> "$out/packages.lock"
    pkg_info -q -n "$p" > "$out/deps"
    while IFS= read -r dep; do
        [ -n "$dep" ] || continue
        pkg_info -e "$dep" >> "$queue"
    done < "$out/deps"
done
LC_ALL=C sort -o "$out/packages.lock" "$out/packages.lock"
rm -f "$queue" "$out/deps"
[ -s "$out/packages.lock" ]
while IFS= read -r p; do
    case "$p" in ''|*[!A-Za-z0-9._+-]*) exit 1;; esac
    ftp -o "$out/All/$p.tgz" "$repo/$p.tgz"
done < "$out/packages.lock"
cp "$root/scripts/install-offline.sh" "$root/scripts/workspace.sh" "$root/LICENSE" "$out/"
printf '%s\n' "$repo" > "$out/repository.txt"
uname -a > "$out/build-host.txt"
(cd "$out"; export LC_ALL=C; for p in All/*.tgz packages.lock install-offline.sh workspace.sh LICENSE repository.txt build-host.txt; do cksum -a SHA256 "$p" || exit 1; done > SHA256)
echo "Candidate offline bundle: $out"
