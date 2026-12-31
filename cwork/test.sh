#!/bin/sh
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf 'a\000b\n' >"$tmp/a"
./copy <"$tmp/a" | cmp - "$tmp/a"
./cat "$tmp/a" "$tmp/a" >"$tmp/out"
cat "$tmp/a" "$tmp/a" | cmp - "$tmp/out"
if ./cat "$tmp/no"; then exit 1; fi
ln -s a "$tmp/link"
./ls "$tmp" | grep '^l.*link'
./machine
printf '= 4\n* 5\n/ 0\nq\n' | ./calc | grep '20 > bad'
printf 'a\none\na\ntwo\nd\np\nw\n' | ./edit "$tmp/note"
printf 'one\n' | cmp - "$tmp/note"
if printf 'w\nQ\n' | ./edit "$tmp/note"; then exit 1; fi
printf 'cd /tmp\npwd\nexit\n' | ./shell | grep /tmp
./watch -1 | grep COMMAND
echo 'Terminal tests passed'
