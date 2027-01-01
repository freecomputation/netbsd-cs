#!/bin/sh
# Only for the exact installation stages in run.py. See reproduction/registrations.py.
. /mnt/guard.sh
work=$(mktemp -d /var/tmp/qa-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
# pkg_admin must report exactly the expected status, file count and diagnostics.
expected=0
case $(packages) in
b2f51541a118fe85164a8324b884a85801588efcfe6aa599db91fd1c7edaeeeb)
    files=13490 count=46 pin=none ;;
16e4b373e147175d50b8281c08fecc88454a9f771fe689879bb83deb68b98001)
    files=82893 count=300 pin=03fd5b3bc1f5fd5b905ff70d3a2b7e4b09392fcb5d7f36d43bd109a40250be39 ;;
287cdadbdcc23420fbdcb066b89fb503028761edbf1e2be48a137f3e85043416)
    files=220593 count=792 pin=87184985586a68ad28b02968d992945113aae8bb74576b941454f2eb31426c2b ;;
*) fail 'Unexpected package selection' ;;
esac
config=/usr/pkg/lib/ocaml/ld.conf
: >"$work/expected"
if [ "$pin" != none ]; then
    # Findlib hooks append reviewed library directories to the original two lines.
    # Any other byte, ownership or mode change fails, including a reverted file.
    for path in /usr/pkg /usr/pkg/lib /usr/pkg/lib/ocaml /usr/pkg/lib/ocaml/site-lib; do
        [ -d "$path" ] && [ ! -L "$path" ] && [ "$(stat -f '%u:%p' "$path")" = 0:40755 ] || fail 'Unsafe OCaml directory'
    done
    [ -f "$config" ] && [ ! -L "$config" ] && [ "$(stat -f '%u:%g:%p:%l' "$config")" = 0:0:100644:1 ] || fail 'Unsafe OCaml configuration'
    [ "$(cksum -q -a SHA256 "$config")" = "$pin" ] || fail 'Unexpected OCaml search path'
    while IFS= read -r path; do
        # Findlib registers this entry before the workstation packages supply
        # it. Its parent is checked above. Reject even a dangling link here.
        if [ "$count" = 300 ] && [ "$path" = /usr/pkg/lib/ocaml/site-lib/stublibs ]; then
            [ ! -e "$path" ] && [ ! -L "$path" ] || fail 'Unexpected OCaml stub directory entry'
            continue
        fi
        [ -d "$path" ] && [ ! -L "$path" ] && [ "$(stat -f '%u:%p' "$path")" = 0:40755 ] || fail 'Unsafe OCaml library directory'
    done <"$config"
    printf '%s fails MD5 checksum\n' "$config" >"$work/expected"
    expected=1
fi
printf 'Checked %s files from %s packages.\nDone.\n' "$files" "$count" >>"$work/expected"
rc=0
pkg_admin check >"$work/result" 2>&1 || rc=$?
if [ "$rc" != "$expected" ] || ! cmp -s "$work/expected" "$work/result"; then
    diff -u "$work/expected" "$work/result" |head -20
    fail 'Review installed file check'
fi
cat "$work/result"
if [ "$pin" != none ]; then
    [ "$(cksum -q -a SHA256 "$config")" = "$pin" ] || fail 'OCaml configuration changed during verification'
    echo 'Verified the registered OCaml configuration separately with SHA256'
fi
echo 'Installed package file check completed'
