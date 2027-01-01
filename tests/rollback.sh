#!/bin/sh
# Run the rollback function in a fixture with no host administrator privileges.
set -eu
cd "$(dirname "$0")/.."
. ./libexec/cs-trust
. ./libexec/cs-maintain
require_root() { :; }
trusted() { [ ! -L "$1" ]; }
current() { cat "$state/current"; }
mode() { LC_ALL=C ls -ld "$1" | cut -c1-10; }
confirm() { [ "$(mode "$state/lock")" = drwx------ ]; }
for mask in 077 000 027; do (
    state=$(mktemp -d)
    trap 'rm -rf "$state"' EXIT
    trap 'exit 1' HUP INT TERM
    first=0123456789abcdef0123456789abcdef01234567
    second=0123456789abcdef0123456789abcdef01234568
    mkdir -p "$state/revisions/$second/libexec"
    touch "$state/revisions/$second/libexec/csupdate"
    printf '%s\n' "$first" >"$state/current"
    printf '%s\n' "$second" >"$state/previous"
    (umask "$mask"; rollback)
    [ "$(cat "$state/current")" = "$second" ]
    [ "$(cat "$state/previous")" = "$first" ]
    [ ! -e "$state/lock" ]
    for name in current previous; do
        [ "$(mode "$state/$name")" = -rw-r--r-- ] || { echo "Unexpected mode for $name after rollback with umask $mask" >&2; exit 1; }
    done
); done
echo 'Rollback access checks passed.'
