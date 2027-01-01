#!/bin/sh
# Check exact package membership after each separate install operation.
. /mnt/guard.sh
work=$(mktemp -d /var/tmp/profile-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
for lock in "$state"/*.lock; do
    name=${lock##*/};name=${name%.lock}
    cmp "$lock" "$base/profiles/$name.list"
    echo "Profile $name verified"
done
csupdate offline builds
cat "$state"/*.lock |sort -u > "$work/expected"
pkg_info -e '*' |sort > "$work/installed"
cmp "$work/expected" "$work/installed"
awk 'END{print NR,"unique installed packages"}' "$work/installed"
cksum -a SHA256 "$work/installed" |awk '{print "Package list SHA256",$NF}'
awk '{print "Package "$1" "}' "$work/installed" >"$work/patterns"
cat "$base"/profiles/*.audit | grep -F -f "$work/patterns" |sort -u > "$work/expected-audit"
rc=0
csupdate offline audit > "$work/full-audit" || rc=$?
if [ -s "$work/expected-audit" ]; then [ "$rc" = 1 ]; else [ "$rc" = 0 ]; fi
sort -u "$work/full-audit" >"$work/actual-audit"
cmp "$work/expected-audit" "$work/actual-audit"
awk '{matchname[$2]=1}END{for (k in matchname)n++;print n+0,"affected versions in the signed snapshot"}' "$work/actual-audit"
echo 'Profile and advisory comparison passed'
