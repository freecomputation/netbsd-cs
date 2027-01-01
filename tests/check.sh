#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python=$(command -v python3.13 || command -v python3)
export PYTHONDONTWRITEBYTECODE=1
for f in build/*.sh build/native/*.sh scripts/*.sh tests/*.sh research/*/*.sh; do sh -n "$f"; done
awk '!/^#/ && NF {if (NF != 1 || $1 !~ /^[a-zA-Z0-9._+-]+$/ || seen[$1]++) exit 1; n++} END {if (!n) exit 1}' packages/core.txt
sh scripts/provision.sh --plan
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
if sh build/fetch-installer.sh invalid "$tmp/no-download"; then exit 1; fi
[ ! -e "$tmp/no-download" ]
mkdir -p "$tmp/src/usr.sbin/sysinst"
printf 'void do_install(void) {\n\troot_pw_setup();\n}\n' > "$tmp/src/usr.sbin/sysinst/install.c"
"$python" build/patch-sysinst.py "$tmp/src"
"$python" build/patch-sysinst.py "$tmp/src"
[ "$(grep -c 'End NetBSD-CS hook' "$tmp/src/usr.sbin/sysinst/install.c")" -eq 1 ]
printf 'unexpected source\n' > "$tmp/src/usr.sbin/sysinst/install.c"
if "$python" build/patch-sysinst.py "$tmp/src"; then exit 1; fi
cc -std=c99 -Wall -Wextra -Werror research/algorithms/insertion.c -o "$tmp/insertion"
[ "$("$tmp/insertion")" = '1 2 3 4 5' ]
sh -n install.sh
for f in libexec/cs-* libexec/csupdate; do sh -n "$f"; done
sh install.sh --plan > "$tmp/install-plan"
grep -q 'NetBSD-CS Git installation plan' "$tmp/install-plan"
sh libexec/csupdate help | grep -q 'upgrade REV'
if sh libexec/csupdate invalid-command; then exit 1; fi
if sh install.sh --invalid; then exit 1; fi
if [ "$(id -u)" -ne 0 ]; then
    mkdir "$tmp/home"
    printf 'personal config\n' > "$tmp/home/.emacs"
    HOME="$tmp/home" sh install.sh --user
    HOME="$tmp/home" sh install.sh --user
    [ "$(cat "$tmp/home/.emacs")" = 'personal config' ]
    [ -f "$tmp/home/.xinitrc" ] && [ -d "$tmp/home/computation/algorithms" ]
fi
cc -std=c99 -Wall -Wextra -Werror -pthread research/parallel-computing/threads.c -o "$tmp/threads"
[ "$("$tmp/threads")" = 5050 ]
"$python" research/mathematics/numerics.py
sh libexec/csupdate help | grep -q 'desktop apply|restore'
sh libexec/csupdate help | grep -q 'browser dillo|lynx'
! grep -Ei 'chatgpt|javascript|compatibility' config/WMRootMenu
sh libexec/csupdate help | grep -q 'network install'
sh libexec/csupdate help | grep -q 'Ledger'
! grep -qi 'chatgpt' libexec/cs-app
grep -q 'launch network' config/WMRootMenu
sh libexec/csupdate network help | grep -q 'ctrl_interface'
sh libexec/csupdate help | grep -q 'csupdate upgrade            '
sh libexec/csupdate help | grep -q 'controls apply|safe|restore'
grep -q 'WindowTitleMinHeight 26' libexec/cs-controls
grep -q 'launch files' config/WMRootMenu
grep -q 'panel_items = TSC' config/tint2rc
sh libexec/csupdate help | grep -q 'chalk source'
sh libexec/csupdate help | grep -q 'chalk build'
sh libexec/csupdate help | grep -q 'chalk enable'
grep -Fq 'WorkspaceBack = (solid, "rgb:50/50/75");' config/Chalk.style
if grep -E 'render-wallpaper|wmsetbg|xsetroot' config/xinitrc libexec/cs-desktop; then exit 1; fi
sh -n config/xinitrc
sh tests/chalk-session.sh
sh tests/chalk-ui.sh
if [ "$(id -u)" -ne 0 ]; then
    sh libexec/csupdate lab --list | grep -q '^insertion '
    sh libexec/csupdate lab insertion threads > "$tmp/labs-pass"
    grep -Fxq '2 passed, 0 failed, 0 missing tools' "$tmp/labs-pass"
    if sh libexec/csupdate lab insertion nonexistent > "$tmp/labs-invalid"; then exit 1; else [ "$?" -eq 2 ]; fi
    [ ! -s "$tmp/labs-invalid" ]
fi
mkdir "$tmp/lab-tools"
for tool in awk cat mktemp rm; do
    ln -s "$(command -v "$tool")" "$tmp/lab-tools/$tool"
done
printf '#!/bin/sh\necho sat\n' > "$tmp/lab-tools/z3"
chmod +x "$tmp/lab-tools/z3"
printf '#!/bin/sh\necho 6\n' > "$tmp/lab-tools/sqlite3"
chmod +x "$tmp/lab-tools/sqlite3"
if PATH="$tmp/lab-tools" /bin/sh libexec/cs-labs "$PWD" invariant threads sql > "$tmp/labs-errors" 2>&1; then
    exit 1
fi
grep -Fxq '  Observed: sat' "$tmp/labs-errors"
grep -Fxq '  MISSING cc' "$tmp/labs-errors"
grep -Fxq '1 passed, 1 failed, 1 missing tools' "$tmp/labs-errors"
if [ "$(uname -s)" != NetBSD ] || [ "$(id -u)" = 0 ]; then
    if sh libexec/csupdate chalk build; then exit 1; fi
fi
sh libexec/csupdate chalk help | grep -q 'GPL-2.0-or-later'
test -s config/chalk/0001-interaction.patch
test -s config/chalk/0003-libpng16.patch
mkdir "$tmp/pari-path"
printf '#!/bin/sh\nexit 0\n' > "$tmp/pari-path/gp-2.15"
chmod +x "$tmp/pari-path/gp-2.15"
[ "$(PATH="$tmp/pari-path" /bin/sh libexec/cs-pari resolve)" = "$tmp/pari-path/gp-2.15" ]
if PATH="$tmp/empty" /bin/sh libexec/cs-pari resolve; then exit 1; fi
sh tests/laboratory.sh
sh tests/profiles.sh
sh tests/rollback.sh
"$python" tests/native.py
"$python" tests/package-builds.py
"$python" tests/program-check.py
"$python" tests/recovery.py
echo 'Host checks passed. Boot and offline installation require a separate guest test.'
