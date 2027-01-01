#!/bin/sh
# Compare SHA256.review with an independently retained digest before using this script.
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin LC_ALL=C TZ=UTC
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
[ "$(id -u)" != 0 ] && [ "$(uname -s)" = NetBSD ] || { echo 'Run as an ordinary NetBSD user.' >&2;exit 2; }
case "$#:${1:-}" in 0:|1:--quick) ;; *) echo 'Usage: sh verify-kit.sh [--quick]' >&2;exit 2;; esac
cd "$(dirname "$0")"
python3.13 -IBS kit-contents.py
cksum -a SHA256 -c SHA256.inputs
for dir in verification catalog review base-reference licenses quarterly recipes distfiles schema; do
    (cd "$dir" && cksum -a SHA256 -c SHA256)
done
rev=$(cat REVISION)
[ "$(git bundle list-heads seed/netbsd-cs.bundle HEAD)" = "$rev HEAD" ] || { echo 'Unexpected distribution bundle revision.' >&2;exit 1; }
[ "$(git bundle list-heads codex-inputs/port.bundle HEAD)" = "$(cat codex-inputs/REVISION) HEAD" ] || { echo 'Unexpected CLI bundle revision.' >&2;exit 1; }
python3.13 -IBS coverage.py --check
python3.13 -IBS quarterly.py --index-only
# Validate the exact snapshot behind the warnings. Known matches still require review.
scratch=$(mktemp -d /tmp/verify-cs.XXXXXXXX)
trap 'rm -rf "$scratch"' EXIT
trap 'exit 1' HUP INT TERM
status=0
python3.13 -IBS audit-catalog.py >"$scratch/audit" || status=$?
cat "$scratch/audit"
cmp validation/frozen-audit.txt "$scratch/audit"
python3.13 -IBS advisory-impact.py --check
[ "$status" = 1 ] || { echo 'Unexpected audit result for this frozen catalog.' >&2;exit 1; }
if command -v xmllint >/dev/null 2>&1; then
    python3.13 -IBS bom.py --check --schema netbsd-cs.cdx.xml
else
    python3.13 -IBS bom.py --check netbsd-cs.cdx.xml
    echo 'XML schema validation skipped. It requires xmllint.'
fi
printf 'Local review files, software inventories and source identities checked for %s.\n' "$rev"
if [ "$#" = 1 ]; then
    echo 'Quick check complete. The large archives, rebuild inputs and actual image bytes still need a full check.'
    exit 0
fi
for dir in seed codex-inputs pkgsrc; do
    echo "Checking $dir"
    (cd "$dir" && cksum -a SHA256 -c SHA256)
done
# This runs code from the pinned, separately reviewed distribution bundle.
git clone -q --no-checkout "$PWD/seed/netbsd-cs.bundle" "$scratch/source"
git -C "$scratch/source" -c advice.detachedHead=false checkout -q --detach "$rev"
[ "$(git -C "$scratch/source" rev-parse HEAD)" = "$rev" ]
git -C "$scratch/source" fsck --full --no-progress
if ! command -v gpgv >/dev/null 2>&1; then
    echo 'Using the preserved verifier. See validation/provenance.md for the GnuPG advisory matches.'
    export PATH="$PATH:$PWD/verification/bin"
fi
python3.13 -IBS - "$scratch/source" "$PWD/seed/cache" "$scratch/auth" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[1])/'build/native'))
import inputs
inputs.authenticate(Path(sys.argv[2]), Path(sys.argv[3]))
print('Original signatures, 20 release sets, five source sets, book archives and project pins passed.')
PY
python3.13 -IBS -u quarterly.py
python3.13 -IBS -u package-policy.py
python3.13 -IBS -u recipe-check.py "$scratch/recipes"
diff -qr recipes "$scratch/recipes"
python3.13 -IBS license-evidence.py "$scratch/licenses"
diff -qr licenses "$scratch/licenses"
python3.13 -IBS distfiles.py --write "$scratch/distfiles"
diff -qr distfiles "$scratch/distfiles"
printf 'Checking both image files with SHA-256 and SHA-512.\n'
cksum -a SHA256 -c SHA256
cksum -a SHA512 -c SHA512
gzip -t netbsd-cs.img.gz
gzip -dc netbsd-cs.img.gz | cmp - netbsd-cs.img
echo 'All saved checksums, package build records and the compressed image round trip passed.'
