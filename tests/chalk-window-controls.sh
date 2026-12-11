#!/bin/sh
# Start an installed Chalk build on a dedicated Xvfb display.
set -eu
wmaker=$1
tmp=$(mktemp -d)
wm_pid=
client_pid=
cleanup() {
    for pid in "$wm_pid" "$client_pid"; do
        if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || :; fi
    done
    if [ -n "$wm_pid" ]; then wait "$wm_pid" 2>/dev/null || :; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
export HOME="$tmp"
export GNUSTEP_USER_ROOT="$tmp/GNUstep"
mkdir -p "$GNUSTEP_USER_ROOT/Defaults"
cat > "$GNUSTEP_USER_ROOT/Defaults/WMRootMenu" <<MENU
("Chalk test menu", ("Open marker", EXEC, "touch $tmp/menu-opened"))
MENU
cat > "$GNUSTEP_USER_ROOT/Defaults/WindowMaker" <<'SETTINGS'
{
    WindowTitleMinHeight = 26;
    WindowTitleMaxHeight = 26;
    TitleJustify = left;
    DisableAnimations = YES;
}
SETTINGS

wait_for() {
    for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
        if "$@"; then return; fi
        sleep 0.15
    done
    cat "$tmp/wmaker.log" >&2
    printf 'Timed out waiting for %s\n' "$*" >&2
    return 1
}

ready() { xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id #'; }
maximized() {
    state=$(xprop -id "$client" _NET_WM_STATE)
    case "$state" in *MAXIMIZED_HORZ*) ;; *) return 1;; esac
    case "$state" in *MAXIMIZED_VERT*) return 0;; *) return 1;; esac
}
restored() { ! xprop -id "$client" _NET_WM_STATE | grep -q 'MAXIMIZED'; }
minimized() { xprop -id "$client" WM_STATE | grep -q 'window state: Iconic'; }
normal() { xprop -id "$client" WM_STATE | grep -q 'window state: Normal'; }

"$wmaker" --no-dock --no-clip --no-autolaunch --dont-restore > "$tmp/wmaker.log" 2>&1 &
wm_pid=$!
wait_for ready

xdotool key super+space
xdotool key Down Return
wait_for test -f "$tmp/menu-opened"

xmessage -title 'Chalk test client' -geometry 320x180+100+110 'Window controls' &
client_pid=$!
client=$(timeout 5 xdotool search --sync --onlyvisible --name '^Chalk test client$')
wait_for normal
# The test theme fixes the title bar at 26 pixels.
geometry() {
    xwininfo -id "$client" | awk '
        /Absolute upper-left X:/ {x=$NF}
        /Absolute upper-left Y:/ {y=$NF}
        /Width:/ {w=$NF}
        /Height:/ {h=$NF}
        END {print x, y, w, h}'
}
initial=$(geometry)
set -- $initial
xdotool mousemove "$(($1 + $3 - 40))" "$(($2 - 13))" click 1
wait_for maximized
set -- $(geometry)
xdotool mousemove "$(($1 + $3 - 40))" "$(($2 - 13))" click 1
wait_for restored
test "$(geometry)" = "$initial"

set -- $initial
xdotool mousemove "$(($1 + 13))" "$(($2 - 13))" click 1
wait_for minimized
echo 'Windows+Space, maximize, restore and minimize passed under Xvfb.'
