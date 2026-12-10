#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
for f in build/*.sh scripts/*.sh tests/*.sh; do sh -n "$f"; done
awk '!/^#/ && NF {if (NF != 1 || $1 !~ /^[a-zA-Z0-9._+-]+$/ || seen[$1]++) exit 1; n++} END {if (!n) exit 1}' packages/core.txt
sh scripts/provision.sh --plan
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
if sh build/fetch-installer.sh invalid "$tmp/no-download"; then exit 1; fi
[ ! -e "$tmp/no-download" ]
echo 'Host checks passed; no boot or offline installation validated.'
