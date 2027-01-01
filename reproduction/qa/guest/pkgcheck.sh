#!/bin/sh
. /mnt/guard.sh
work=$(mktemp -d /var/tmp/qa-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
pkg_admin check >"$work/result" 2>&1 || { tail -12 "$work/result"; exit 1; }
if grep -Ei '(mismatch|missing|incorrect|modified|unable to|not found|changed|does not exist|can.t open|permission denied|checksum failed)' "$work/result" |cut -c1-125 >"$work/issues" && [ -s "$work/issues" ]; then
    head -12 "$work/issues";exit 1
fi
tail -c 250 "$work/result" | tail -2
printf 'Installed package file check completed\n'
