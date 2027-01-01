#!/bin/sh
# Record versions of the native image and compilation tools without recording the user or machine.
set -eu
export LC_ALL=C TZ=UTC PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin
[ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] && [ "$(id -u)" != 0 ] || exit 2
version() {
    program=$1;shift
    command -v "$program" >/dev/null
    text=$("$program" "$@" 2>&1)
    printf '%-14s %s\n' "${program##*/}" "$(printf '%s\n' "$text"|head -1)"
}
uname -srm
version /usr/bin/cc --version
version /usr/bin/ld --version
version /usr/bin/gzip -V
version /usr/sbin/pkg_admin -V
version git --version
version python3.13 --version
for item in makefs make fdisk disklabel installboot pax tar pkg_admin cksum gzip; do
    cksum -a SHA256 "$(command -v "$item")"
done
if [ "${1:-}" = '--components' ]; then
    version rustc --version
    version cargo --version
    version clang --version
    version cmake --version
    version gmake --version
    version bindgen --version
    version protoc --version
    version pkg-config --version
    version bash --version
    version rg --version
    version perl -e 'print $^V'
    printf 'Go is restored from the locked go126 archive by the worker builder.\n'
elif [ "$#" != 0 ]; then exit 2; fi
