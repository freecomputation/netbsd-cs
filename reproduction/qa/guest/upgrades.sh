#!/bin/sh
# Exercise the installed upgrade and rollback code with a local test-only Git history.
. /mnt/guard.sh
[ -f "$base/dist/libexec/cs-profile" ] || fail 'This test needs a build with profile retention.'
original=$(cat "$base/REVISION")
[ "$(cat "$state/current")" = "$original" ] || fail 'Start with the installed revision.'
work=$(mktemp -d /var/tmp/local-upgrade.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export HOME=$work GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
repo=$work/git
lib=$work/fixture/libexec
policy=$work/policy
mkdir -p "$lib" "$policy"
# These are the only changes to the copy of the installed test dispatcher.
# Keep the real CLI, administrator signing policy and Git hosting untouched.
source=$state/revisions/$original/libexec
sed "s|^url=.*|url=$repo|" "$source/csupdate" >"$lib/csupdate"
sed "s|/etc/netbsd-cs|$policy|g" "$source/cs-maintain" >"$lib/cs-maintain"
cp "$source/cs-trust" "$lib/"
grep -Fxq "url=$repo" "$lib/csupdate"
grep -Fq "policy=$policy/allowed_signers" "$lib/cs-maintain"
cksum -a SHA256 /etc/skel/.xinitrc /etc/skel/.emacs /usr/local/bin/csupdate "$state/foundation.lock" "$base/REVISION" >"$work/preserved"
before=$(packages)
[ -n "$before" ] && [ -n "$original" ]
git clone --quiet --no-checkout /mnt/source.bundle "$repo"
gitq() { git -C "$repo" "$@"; }
gitq checkout -q -B main "$original"
gitq config user.name 'Offline QA'
gitq config user.email 'fixture@netbsd-cs.invalid'
gitq config gpg.format ssh
for key in test other; do
    ssh-keygen -q -t ed25519 -f "$work/$key" -N '' -C 'fixture@netbsd-cs.invalid'
done
gitq config user.signingkey "$work/test"
allow() { printf 'fixture@netbsd-cs.invalid %s\n' "$(cat "$work/$1.pub")" > "$policy/allowed_signers"; }
upgrade() { sh "$lib/csupdate" upgrade "$@"; }
assert_current() {
    [ "$(cat "$state/current")" = "$1" ] || fail 'Unexpected active revision'
    [ "$(packages)" = "$before" ] || fail 'Installed packages changed'
    [ ! -e "$state/lock" ] || fail 'Stale lock'
    cksum -a SHA256 -c "$work/preserved" >/dev/null
    [ "$(stat -f %p "$state/current")" = 100644 ] || fail 'Unexpected mode on active revision'
    su -l student -c 'csupdate status && csupdate lab paging' >/dev/null || fail 'Ordinary user lost access after a revision switch'
}
reject() {
    expect=$1;shift
    if printf 'yes\n' | upgrade "$@" >"$work/result" 2>&1; then fail 'Unexpected accepted update'; fi
    if ! grep -Eqi "$expect" "$work/result"; then tail -8 "$work/result";fail 'Unexpected reason for refusal';fi
}
reject 'signer policy'
allow test
printf 'Temporary test document 1\n' > "$repo/docs/QA.txt"
gitq add docs/QA.txt
gitq commit -qm 'Unpublished local QA fixture 1'
first=$(gitq rev-parse HEAD)
reject 'Expected SSH signature'
assert_current "$original"
echo 'PASS missing policy and unsigned revision refused'
printf 'Temporary test document 2\n' > "$repo/docs/QA.txt"
gitq add docs/QA.txt
gitq commit -q -S -m 'Unpublished local QA fixture 2'
second=$(gitq rev-parse HEAD)
allow other
reject 'No principal matched|Bad .*signature|could not verify|not authorized'
assert_current "$original"
allow test
if printf 'no\n' | upgrade >"$work/result" 2>&1; then fail 'Declined update changed the active revision'; fi
grep -q 'Type yes' "$work/result" || { tail -8 "$work/result";exit 1; }
assert_current "$original"
echo 'PASS untrusted signer and declined update refused'
printf 'yes\n' | upgrade >"$work/result" 2>&1 || { tail -10 "$work/result";exit 1; }
assert_current "$second"
[ "$(cat "$state/previous")" = "$original" ]
cmp "$repo/docs/QA.txt" "$state/revisions/$second/docs/QA.txt"
csupdate doctor >/dev/null
reject 'Non-forward update' "$first"
assert_current "$second"
echo 'PASS trusted signed forward update and non-forward refusal'
printf 'yes\n' | csupdate rollback >/dev/null
assert_current "$original"
[ "$(cat "$state/previous")" = "$second" ]
printf 'yes\n' | upgrade "$first" >"$work/result" 2>&1 || { tail -8 "$work/result";exit 1; }
assert_current "$first"
printf 'yes\n' | csupdate rollback >/dev/null
assert_current "$original"
csupdate doctor >/dev/null
echo 'PASS reviewed exact revision and two rollbacks with original profile and packages'
