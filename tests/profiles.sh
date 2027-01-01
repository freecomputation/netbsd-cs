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
    if initial_provision "$mode" existing "$state"; then exit 1; fi
done
: > "$state/languages.lock"
[ "$(project_profile online "$state")" = foundation ]
: > "$state/workstation.lock"
[ "$(project_profile online "$state")" = core ]
if initial_provision online existing "$state"; then exit 1; fi
echo 'Profile preservation checks passed.'
find_tool=$PWD/libexec/cs-find
guide_tool=$PWD/libexec/cs-guide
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
    mkdir guide
    printf 'name\tpkgsrc\tprofiles\tadvisory_matches\tlicense\tarchive_bytes\tinstalled_bytes\tsha256\tdescription\n' >guide/inventory.tsv
    printf 'foo-1\tlang/foo\tone,two\t0\tMIT\t1\t2\tx\tSmall language\nbar+-2\tmath/bar+\ttwo\t3\tMIT\t3\t4\ty\tLinear algebra\n' >>guide/inventory.tsv
    sh "$guide_tool" 'linear ALGEBRA' >out
    grep -Fxq 'bar+-2  math/bar+  [package advisory]' out
    grep -Fxq '   Profiles two*' out
    sh "$guide_tool" 'LANG/foo' >out
    grep -Fxq 'foo-1  lang/foo' out
    grep -Fxq '   Profiles one two*' out
    for word in '.*' '\t' '$(false)'; do
        if sh "$guide_tool" "$word" >out; then exit 1; else [ "$?" = 1 ]; fi
    done
    for word in '' "$(printf 'a\rb')" "$(printf '%081d' 0)"; do
        if sh "$guide_tool" "$word" >out 2>/dev/null; then exit 1; else [ "$?" = 2 ]; fi
        [ ! -s out ]
    done
)
echo 'Package search checks passed.'
sh libexec/cs-labs "$PWD" --extra >"$state/extras"
grep -q 'languages profile' "$state/extras"
grep -q 'workstation profile' "$state/extras"
for extra in '../paths' languages mpi; do
    if sh libexec/cs-labs "$PWD" --extra "$extra" invalid >"$state/invalid" 2>&1; then exit 1; else [ "$?" = 2 ]; fi
done
echo 'Optional exercise selection checks passed.'
python=$(command -v python3.13 || command -v python3)
"$python" -B - <<'PY'
import sys
sys.path.insert(0, 'build/native')
import inputs, registry
assert {'coq', 'ocaml-findlib'} <= set(registry.profiles()['workstation'])
row = {'DEPENDS': ['b>=2', 'a>=1'], 'CONFLICTS': ['older-[0-9]*']}
data = b'@name test-1\n@pkgdep a>=1\n@pkgdep b>=2\n@pkgcfl older-[0-9]*\n'
inputs.metadata(data, 'test-1', row)
for changed in [data.replace(b'test-1', b'test-2'), data.replace(b'>=1', b'>=0'),
                data.replace(b'@pkgcfl', b'@comment'), data + b'@pkgdep a>=1\n',
                data + b'@name\n', data + b'@pkgdep unexpected\n']:
    try:
        inputs.metadata(changed, 'test-1', row)
    except ValueError:
        continue
    raise SystemExit('accepted changed package metadata')
print('Package identity, dependency and conflict checks passed.')
PY
