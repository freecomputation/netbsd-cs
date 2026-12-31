#!/bin/sh
# Compare an executable replay with the saved fixture, then check the proof.
set -eu
umask 077
[ "$(id -u)" != 0 ] && [ "$#" = 0 ] || exit 2
export LC_ALL=C
base=/usr/local/share/netbsd-cs/offline/projects
[ -x "$base/bin/theseus-ccm" ] && [ -f "$base/theseus-ccm/proof/Continuity.v" ] || {
    echo 'The installed Theseus project and worker are required.' >&2
    exit 1
}
for tool in python3.13 coqc coqchk; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. Review the workstation profile." >&2; exit 1; }
done
work=$(mktemp -d /tmp/cs-proof.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export HOME="$work" TMPDIR="$work"
cd "$work"
observed=$(python3.13 -I "$base/theseus-ccm/testdata/handoff.py" "$base/bin/theseus-ccm")
[ "$observed" = befc3695521865dfa11abb92ce3e08f4f8e02f72a3e587d4f26202472fa6e038 ] || exit 1
printf '  Fresh workers agreed at the final checkpoint.\n'
cp "$base/theseus-ccm/proof/Continuity.v" .
coqc -q Continuity.v >assumptions
[ "$(grep -Fxc 'Closed under the global context' assumptions)" = 5 ] || {
    cat assumptions >&2
    exit 1
}
coqchk -silent Continuity
printf '  Coq checked five results about the deterministic execution model.\n'
