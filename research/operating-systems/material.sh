#!/bin/sh
# Extend the original offline course without modifying its example programs.
set -eu
[ "$#" = 1 ] && [ -d "$1" ] && [ ! -L "$1" ] || exit 2
here=$(CDPATH= cd "$(dirname "$0")" && pwd)
sh "$here/apue-source.sh" "$1"
cp "$here/check-copy.sh" "$1/labs/check-copy.sh"
printf '\nsh check-copy.sh ./copy\n' >> "$1/labs/check.sh"
