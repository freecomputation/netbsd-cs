#!/bin/sh
# Only an already built private copy and throwaway test homes.
set -eu
umask 077
[ "$(id -u)" != 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin LC_ALL=C TZ=UTC PYTHONDONTWRITEBYTECODE=1
command -v tmux >/dev/null || { echo 'Install tmux before the terminal checks.' >&2; exit 1; }
# NetBSD sun_path[104] must hold the entire tmux socket name and its terminator.
# Both the build parent and the checkout parent can be private scratch areas.
case "$#:${1:-}" in
    1:*) port=$(CDPATH= cd "$1" && pwd -P); base=$(dirname "$port");;
    2:--preflight) base=$(CDPATH= cd "$2" && pwd -P);;
    *) exit 2;;
esac
near=$(CDPATH= cd "$(dirname "$0")/../.." && pwd -P)
parent=
for dir in "$base" "$near"; do
    case "$dir" in /tmp|/tmp/*) continue;; esac
    socket=$dir/t.XXXXXXXX/h/.codex-test-XXXXXXXX/tmux.sock
    [ "${#socket}" -lt 104 ] || continue
    [ "$(stat -f '%u:%Lp' "$dir")" = "$(id -u):700" ] || continue
    parent=$dir
    break
done
[ -n "$parent" ] || { echo 'Use a short private build or checkout parent outside /tmp (mode 0700, at most 59 bytes).' >&2; exit 1; }
[ "$#" = 1 ] || exit 0
work=$(mktemp -d "$parent/t.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cd "$port"
exe=$PWD/work/target/release/codex
test -x "$exe"
cksum -a SHA256 "$exe"
python3.13 -IBS - "$exe" <<'PY'
from pathlib import Path
import os,sys
exe=Path(sys.argv[1]);data=exe.read_bytes()
for part in [str(Path.home())+'/',str(Path.cwd())]:
    if os.fsencode(part) in data:raise SystemExit('Local checkout or home path still embedded in executable')
print('No private build prefix in executable')
PY
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY PYTHONPATH PYTHONHOME
python3.13 -s tools/media.py
python3.13 -s tools/media.py
mkdir -m700 "$work/unpack" "$work/h"
tar xf out/codex-media.tar.gz -C "$work/unpack"
kit=$work/unpack/codex-netbsd
(cd "$kit" && cksum -a SHA256 -c SHA256 >/dev/null)
cmp "$kit/codex" "$exe"
[ "$(cat "$kit/PORT_COMMIT")" = "$(git rev-parse HEAD)" ]
ldd "$kit/codex" >"$work/deps"
if grep -E 'not found|/usr/pkg/' "$work/deps"; then exit 1; fi
export HOME="$work/h" CODEX_TEST_BINARY="$kit/codex"
for casefile in smoke roundtrip terminal; do
    env -i LC_ALL=C HOME="$HOME" TERM=xterm TZ=UTC PATH="$PATH" CODEX_TEST_BINARY="$CODEX_TEST_BINARY" PYTHONDONTWRITEBYTECODE=1 python3.13 "tests/$casefile.py"
done
env -i LC_ALL=C HOME="$HOME" TERM=xterm TZ=UTC PATH="$PATH" python3.13 -B -m unittest discover -s tests -p 'test_*.py'
cksum -a SHA256 out/codex-media.tar.gz
