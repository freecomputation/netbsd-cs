#!/bin/sh
# Portable catalog checks. The full lab suite runs in an installed guest.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
umask 077
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
labs() { sh "$root/libexec/cs-labs" "$root" "$@"; }
labs --list >"$tmp/list"
awk 'NF < 2 || $1 !~ /^[a-z]+$/ || seen[$1]++ {bad=1} END {exit bad || NR!=22}' "$tmp/list"
labs priority frames precision >"$tmp/output"
grep -Fxq '3 passed, 0 failed, 0 missing tools' "$tmp/output"
for invalid in '../path' 'insertion paths' '--all' 'Priority' 'a*' ''; do
    status=0
    labs priority "$invalid" >"$tmp/rejected" 2>&1 || status=$?
    [ "$status" = 2 ] && ! grep -q 'PASS' "$tmp/rejected" || exit 1
done
mkdir "$tmp/bin"
for cmd in guile3.0 maxima; do
    printf '#!/bin/sh\necho 1\n' >"$tmp/bin/$cmd"
    chmod +x "$tmp/bin/$cmd"
done
[ "$(PATH="$tmp/bin" /bin/sh libexec/cs-guile resolve)" = "$tmp/bin/guile3.0" ]
cp "$tmp/bin/guile3.0" "$tmp/bin/guile"
if PATH="$tmp/bin:$PATH" sh libexec/cs-labs "$root" evaluator squares >"$tmp/failed" 2>&1; then exit 1; fi
grep -Fxq '0 passed, 2 failed, 0 missing tools' "$tmp/failed"
# Check that the expected results catch an incorrect tie break and lost compensation.
mkdir -p "$tmp/src/research/algorithms" "$tmp/src/research/mathematics"
cp -R libexec "$tmp/src/"
sed 's/lhs.arrival < rhs.arrival/lhs.arrival > rhs.arrival/' research/algorithms/priority.c >"$tmp/src/research/algorithms/priority.c"
sed 's/sum + correction/sum - correction/' research/mathematics/precision.c >"$tmp/src/research/mathematics/precision.c"
if sh libexec/cs-labs "$tmp/src" priority precision >"$tmp/failed" 2>&1; then exit 1; fi
grep -Fxq '0 passed, 2 failed, 0 missing tools' "$tmp/failed"
[ "$(grep -c 'Observed:' "$tmp/failed")" = 2 ]
echo 'Laboratory catalog and fault checks passed.'
