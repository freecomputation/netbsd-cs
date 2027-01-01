#!/bin/sh
# Build and exercise Chalk only inside the disconnected, disposable desktop guest.
set -eu
umask 077
export LC_ALL=C PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin
[ "$(id -un)" = student ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
[ "$(cat /mnt/QA_ID)" = netbsd-cs-disconnected-qa ] && [ -s /var/db/netbsd-cs/desktop.lock ] || exit 2
mount | grep -q '/dev/cd0[a-z] on /mnt type cd9660' || exit 2
[ -f /usr/local/share/netbsd-cs/offline/projects/wmaker.tar ] && [ -x /usr/pkg/bin/wmaker ] || exit 2
[ ! -e /tmp/.X142-lock ] && [ ! -e /tmp/.X11-unix/X142 ] || exit 2
work=$(mktemp -d "$HOME/desktop.XXXXXXXX")
export HOME="$work" XDG_CACHE_HOME="$work/cache" GNUSTEP_USER_ROOT="$work/GNUstep"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0
cd "$work"
state=$HOME/.netbsd-cs-chalk
server= manager= client= complete=no
cleanup() {
    for pid in "$client" "$manager" "$server"; do
        if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || :; fi
    done
    wait || :
    rm -f "$work/.Xauthority"
    if [ "$complete" = yes ]; then rm -rf "$work"; else echo "Check private test directory $work" >&2; fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
cksum -a SHA256 /usr/pkg/bin/wmaker >stock
cp /etc/skel/.xinitrc .xinitrc
cp .xinitrc original
csupdate chalk status | grep -Fq 'stock Window Maker'
csupdate chalk build
csupdate chalk ui
csupdate chalk enable
csupdate chalk status | grep -Fq 'Next session: Chalk ('
cmp original "$state/.xinitrc.original"
sh -n .xinitrc
sh -n .xsession
IFS= read -r build <"$state/selected"
wm=$HOME/computation/operating-systems/chalk-builds/$build/install/bin/wmaker
[ -x "$wm" ] && [ -x "$state/ui" ] || exit 1
config=$HOME/computation/operating-systems/chalk-builds/$build/source/config.h
[ -s "$config" ] && grep -Fq '/* #undef HAVE_INOTIFY */' "$config" || exit 1
# Populate the temporary font cache before starting the display readiness checks.
echo 'Preparing fonts for the temporary desktop'
fc-match sans >font.log
[ -s font.log ]
export DISPLAY=:142 XAUTHORITY=$work/.Xauthority
: >"$XAUTHORITY"
python3.13 -IBS -c 'import secrets; print("add :142 .",secrets.token_hex(16))' | xauth -q
[ -s "$XAUTHORITY" ]
Xvfb "$DISPLAY" -auth "$XAUTHORITY" -nolisten tcp -noreset -screen 0 1024x768x24 >server.log 2>&1 &
server=$!
await() {
    tick=0
    until "$@"; do
        for pid in "$server" "$manager" "$client"; do
            if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then
                echo "Process stopped while waiting for $1" >&2
                exit 1
            fi
        done
        tick=$((tick+1))
        if [ "$tick" -gt 300 ]; then echo "Timed out waiting for $1" >&2; exit 1; fi
        sleep 1
    done
}
ready() { xdpyinfo >/dev/null 2>&1; }
managed() { xprop -root _NET_SUPPORTING_WM_CHECK >wm-check.log && grep -q 'window id #' wm-check.log; }
visible() { xwininfo -name "Chalk $1" -stats 2>/dev/null | grep -q 'Map State: IsViewable'; }
await ready
if XAUTHORITY=/dev/null xdpyinfo >/dev/null 2>&1; then echo 'Unauthenticated X connection' >&2; exit 1; fi
echo 'Authenticated display rejected access without its cookie'
mkdir -p "$GNUSTEP_USER_ROOT/Defaults"
printf '%s\n' '("Test", ("Terminal", EXEC, "xterm"))' >"$GNUSTEP_USER_ROOT/Defaults/WMRootMenu"
"$wm" --no-dock --no-clip --no-autolaunch --dont-restore >manager.log 2>&1 &
manager=$!
await managed
echo 'Window Maker manages the temporary display'
for name in Panel Launcher Settings; do
    action=$(printf '%s' "$name" | tr 'A-Z' 'a-z')
    "$state/ui" "$action" >"$name.log" 2>&1 &
    client=$!
    await visible "$name"
    kill -0 "$manager" && kill -0 "$client" || exit 1
    echo "Visible Chalk $name"
    kill "$client"
    wait "$client" 2>/dev/null || :
    client=
done
csupdate chalk disable
csupdate chalk status | grep -Fq 'stock Window Maker'
[ ! -e "$state/selected" ]
cksum -a SHA256 -c stock
complete=yes
echo 'Chalk desktop checks passed'
