#!/bin/sh
set -eu
unset CDPATH
cd "$(dirname "$0")"
case "${1:-}" in
    '') exec less UNIX.txt ;;
    list) sed -n '1,40p' UNIX.txt ;;
    [1-9]|0[1-9]|1[0-9]|2[0-9]|3[0-5])
        n=${1#0}
        line=$(awk -v n="$n" 'prev ~ /^====/ && $1+0 == n { print NR; exit } {prev=$0}' UNIX.txt)
        [ -n "$line" ] || exit 1
        exec less "+${line}g" UNIX.txt ;;
    *) echo 'Use sh read.sh [list or 1 to 35]' >&2; exit 2 ;;
esac
