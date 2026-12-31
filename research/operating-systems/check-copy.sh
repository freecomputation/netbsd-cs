#!/bin/sh
# Supply the compiled APUE copy program. Preserve NULs and high bytes in files.
set -eu
[ "$#" -eq 1 ] || exit 2
export LC_ALL=C
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
awk 'BEGIN {for (i=0; i<8193; i++) printf "%c", (i*97+1)%256}' >"$work/data"
[ "$(wc -c <"$work/data")" -eq 8193 ]
for n in 0 1 4095 4096 4097 8192 8193; do
    dd if="$work/data" of="$work/input" bs=1 count="$n" 2>/dev/null
    [ "$(wc -c <"$work/input")" -eq "$n" ]
    "$1" <"$work/input" >"$work/result"
    cmp "$work/input" "$work/result"
done
echo 'Binary copy passed at seven buffer boundaries.'
