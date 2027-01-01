#!/bin/sh
# Optional self-build from an installed foundation and its trusted installer.
# Run as a regular user in a disconnected test machine. No package installation.
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin LC_ALL=C TZ=UTC
fail() { echo "$*" >&2; exit 1; }
case "$#:${5:-}" in 4:|5:--accept-advisories) ;;
    *) echo 'Usage: sh repeat.sh MOUNT NEW_DIRECTORY COMMIT RAW_SHA256 [--accept-advisories]' >&2; exit 2;;
esac
[ "$(id -u)" != 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || fail 'Use an ordinary NetBSD 11.1 amd64 account.'
case "$1" in /*) ;; *) exit 2;; esac
case "$2" in *[!A-Za-z0-9_+./-]*|*/../*|*/..|*/.) exit 2;; /*) ;; *) exit 2;; esac
case "$3$4" in *[!0-9a-f]*) exit 2;; esac
[ "${#3}" = 40 ] && [ "${#4}" = 64 ] || exit 2
medium=$(CDPATH= cd "$1" && pwd -P)
base=/usr/local/share/netbsd-cs/offline
native=$base/dist/build/native
[ ! -e "$2" ] && [ ! -L "$2" ] || fail 'Use a new output directory.'
[ "$(cat "$base/REVISION")" = "$3" ] && [ "$(cat "$medium/amd64/rebuild/REVISION")" = "$3" ] || fail 'Unexpected installation or media revision.'
# The installed catalog is root-owned. Use its pinned preview to report the
# risks before creating files. Check the full signed report again before use.
preview=$(csupdate offline show workstation) || exit 1
desktop=$(csupdate offline show desktop) || exit 1
packages='python313-3.13.18nb1 gnupg2-2.5.25 libassuan-3.0.2 libgcrypt-1.12.5 libgpg-error-1.62 npth-1.8'
report=$(printf '%s\n' "$preview" "$desktop" | awk -v names="$packages" '
    BEGIN {n=split(names,a); for (i=1;i<=n;i++) want[a[i]]=1}
    $1=="Package" && $2 in want' | sort -u)
[ -n "$report" ] || fail 'Missing advisory preview.'
printf '%s\n' 'The temporary tools use packages with these advisory matches.' "$report" >&2
[ "${5:-}" = --accept-advisories ] || fail 'Stopped before extraction. Review the advisories. You can use maintained external tools instead.'
csupdate offline verify
[ "$(cksum -q -a SHA256 "$base/packages.sha256")" = "$(cat "$native/pkgsrc.sha256")" ] || fail 'Unexpected archive lock.'
mkdir -m 700 "$2"
work=$(CDPATH= cd "$2" && pwd -P)
tools=$(mktemp -d "$work/tools.XXXXXXXX")
trap 'rm -rf "$tools"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$tools/home" "$tools/bin" "$tools/lib"
cd "$base"
for pkg in $packages; do
    file=All/$pkg.tgz
    [ -f "$file" ] && [ ! -L "$file" ] || fail "Missing $pkg"
    digest=$(cksum -q -a SHA256 "$file")
    grep -Fqx "SHA256 ($file) = $digest" packages.sha256 || fail "Hash mismatch for $pkg"
    echo "$pkg"
done > "$tools/list"
rc=0
pkg_admin -C "$base/pkg_install.conf" audit-batch -s "$tools/list" >"$tools/audit" 2>"$tools/errors" || rc=$?
[ "$rc" = 1 ] && [ ! -s "$tools/errors" ] && [ "$(sort -u "$tools/audit")" = "$report" ] || fail 'Signed audit differs from the preview.'
# Extract just the interpreter, standard library, verifier and four libraries.
# The directory is private. No package hooks run and no user profile changes.
tar -xf All/python313-3.13.18nb1.tgz --exclude '*/__pycache__/*' --exclude '*/test/*' -C "$tools" bin/python3.13 lib/libpython3.13.so.1.0 lib/python3.13
tar -xOf All/gnupg2-2.5.25.tgz bin/gpgv >"$tools/bin/gpgv"
chmod 700 "$tools/bin/gpgv"
tar -xOf All/libassuan-3.0.2.tgz lib/libassuan.so.9.0.2 >"$tools/lib/libassuan.so.9"
tar -xOf All/libgcrypt-1.12.5.tgz lib/libgcrypt.so.20.9.0 >"$tools/lib/libgcrypt.so.20"
tar -xOf All/libgpg-error-1.62.tgz lib/libgpg-error.so.0.43.0 >"$tools/lib/libgpg-error.so.0"
tar -xOf All/npth-1.8.tgz lib/libnpth.so.0.3.0 >"$tools/lib/libnpth.so.0"
python() {
    env -i HOME="$tools/home" GNUPGHOME="$tools/home" PATH="$tools/bin:$PATH" LD_LIBRARY_PATH="$tools/lib" LC_ALL=C TZ=UTC "$tools/bin/python3.13" -B -S "$@"
}
python -I "$native/recover.py" "$medium" "$work/inputs" "$3"
python "$work/inputs/source/build/native/workstation.py" build "$work/inputs/cache" "$work/image"
[ "$(cksum -q -a SHA256 "$work/image/netbsd-cs.img")" = "$4" ] || fail 'Rebuilt image differs from the expected SHA-256.'
echo "Verified $work/image/netbsd-cs.img against $4"
