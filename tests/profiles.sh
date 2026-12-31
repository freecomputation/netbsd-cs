#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./libexec/cs-profile
state=$(mktemp -d)
trap 'rm -rf "$state"' EXIT
trap 'exit 1' HUP INT TERM
[ "$(project_profile online "$state")" = core ]
[ "$(project_profile offline "$state")" = core ]
[ "$(project_profile media "$state")" = foundation ]
initial_provision online '' "$state"
for mode in offline media; do
    if initial_provision "$mode" '' "$state"; then exit 1; fi
done
if initial_provision online existing "$state"; then exit 1; fi
if project_profile unexpected "$state"; then exit 1; fi
: > "$state/foundation.lock"
for mode in online offline media; do
    [ "$(project_profile "$mode" "$state")" = foundation ]
    if initial_provision "$mode" '' "$state"; then exit 1; fi
    if initial_provision online existing "$state"; then exit 1; fi
done
: > "$state/languages.lock"
[ "$(project_profile online "$state")" = foundation ]
: > "$state/workstation.lock"
[ "$(project_profile online "$state")" = core ]
if initial_provision online existing "$state"; then exit 1; fi
echo 'Profile preservation checks passed.'
find_tool=$PWD/libexec/cs-find
(
    cd "$state"
    mkdir profiles
    printf 'name\tpkgsrc\nfoo-1\tlang/foo\nbar+-2\tmath/bar+\n' >packages.tsv
    printf 'foo-1\n' >profiles/one.list
    printf 'foo-1\nbar+-2\n' >profiles/two.list
    : >profiles/one.audit
    echo 'Package bar+-2 has an advisory' >profiles/two.audit
    sh "$find_tool" FOO >first
    grep -Fxq '   Profiles one two*' first
    grep -Fxq 'foo-1  lang/foo' first
    sh "$find_tool" 'math/bar+' >second
    grep -Fxq 'bar+-2  math/bar+  [package advisory]' second
    grep -Fxq '   Profiles two*' second
    if sh "$find_tool" missing >/dev/null; then exit 1; else [ "$?" = 1 ]; fi
    for word in '' '*' '.*' 'two words' '$(false)'; do
        if sh "$find_tool" "$word" >out 2>/dev/null; then exit 1; else [ "$?" = 2 ]; fi
        [ ! -s out ]
    done
)
echo 'Package search checks passed.'
