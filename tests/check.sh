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
mkdir -p "$tmp/src/usr.sbin/sysinst"
printf 'void do_install(void) {\n\troot_pw_setup();\n}\n' > "$tmp/src/usr.sbin/sysinst/install.c"
python3 build/patch-sysinst.py "$tmp/src"
python3 build/patch-sysinst.py "$tmp/src"
[ "$(grep -c 'End NetBSD-CS hook' "$tmp/src/usr.sbin/sysinst/install.c")" -eq 1 ]
printf 'unexpected source\n' > "$tmp/src/usr.sbin/sysinst/install.c"
if python3 build/patch-sysinst.py "$tmp/src"; then exit 1; fi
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
python3 research/mathematics/numerics.py
sh libexec/csupdate help | grep -q 'desktop apply|restore'
sh libexec/csupdate help | grep -q 'browser dillo|lynx'
! grep -Ei 'chatgpt|javascript|compatibility' config/WMRootMenu
sh libexec/csupdate help | grep -q 'network install'
sh libexec/csupdate help | grep -q 'xfce4\|Xfce Terminal'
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
test -s docs/assets/wallpaper.png
python3 -c 'from pathlib import Path; assert Path("docs/assets/wallpaper.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")'
grep -Fq 'WorkspaceBack = (mpixmap, "/usr/local/share/netbsd-cs/wallpaper.png"' config/Chalk.style
grep -Fq 'wmsetbg -u -a -S -b rgb:15/18/21' config/xinitrc
grep -Fq 'wmsetbg -u -a -S -b rgb:15/18/21' libexec/cs-desktop
grep -Fq 'docs/assets/wallpaper.png' libexec/cs-deploy
grep -Fq 'docs/assets/wallpaper.png' build/integrated-media.sh
grep -Fq 'install -m 644 wallpaper.png /usr/local/share/netbsd-cs/wallpaper.png' scripts/finish-install.sh
sh -n config/xinitrc
sh tests/chalk-session.sh
if [ "$(uname -s)" != NetBSD ] || [ "$(id -u)" = 0 ]; then
    if sh libexec/csupdate chalk build; then exit 1; fi
fi
sh libexec/csupdate chalk help | grep -q 'GPL-2.0-or-later'
test -s config/chalk/0001-interaction.patch
mkdir "$tmp/pari-path"
printf '#!/bin/sh\nexit 0\n' > "$tmp/pari-path/gp-2.15"
chmod +x "$tmp/pari-path/gp-2.15"
[ "$(PATH="$tmp/pari-path" /bin/sh libexec/cs-pari resolve)" = "$tmp/pari-path/gp-2.15" ]
if PATH="$tmp/empty" /bin/sh libexec/cs-pari resolve; then exit 1; fi
echo 'Host checks passed; no boot or offline installation validated.'
