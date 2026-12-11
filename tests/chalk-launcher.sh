#!/bin/sh
# Run inside a dedicated Xvfb session.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
pid=
cleanup() {
    if [ -n "$pid" ]; then
        kill "$pid" 2>/dev/null || :
        wait "$pid" 2>/dev/null || :
    fi
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

cat > "$tmp/csupdate" <<'STUB'
#!/bin/sh
[ "$#" -eq 2 ] && [ "$1" = launch ] || exit 2
printf '%s\n' "$2" > "$CHALK_TEST_LAUNCH"
STUB
chmod +x "$tmp/csupdate"
CHALK_TEST_LAUNCH="$tmp/launch"
export CHALK_TEST_LAUNCH
cc -std=c99 -Wall -Wextra -Werror "-DCSUPDATE_PATH=\"$tmp/csupdate\"" \
    config/chalk/ui.c -lX11 -o "$tmp/ui"

open_window() {
    rm -f "$CHALK_TEST_LAUNCH"
    "$tmp/ui" "$1" &
    pid=$!
    window=$(timeout 5 xdotool search --sync --onlyvisible --name "^Chalk $2$")
    xdotool windowfocus --sync "$window"
}

expect_launch() {
    for attempt in 1 2 3 4 5 6 7 8 9 10; do
        [ ! -s "$CHALK_TEST_LAUNCH" ] || break
        sleep 0.1
    done
    actual=$(cat "$CHALK_TEST_LAUNCH" 2>/dev/null || :)
    if [ "$actual" != "$1" ]; then
        printf 'Expected %s, launcher dispatched %s\n' "$1" "${actual:-nothing}" >&2
        exit 1
    fi
    wait "$pid"
    pid=
}

open_window launcher Launcher
xdotool type --delay 0 'offline research'
xdotool key --delay 0 Return
expect_launch reading-room

open_window launcher Launcher
xdotool type --delay 0 'zzzzzz'
xdotool key --delay 0 Return ctrl+u End KP_Enter
expect_launch settings

open_window launcher Launcher
xdotool key --delay 0 End
xdotool click 4
xdotool key --delay 0 Return
expect_launch doctor

open_window settings Settings
xdotool type --delay 0 'graphics diagnostics'
xdotool mousemove --window "$window" 35 145 click 1
expect_launch graphics

open_window launcher Launcher
xdotool key --delay 0 Escape
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.1
done
! kill -0 "$pid" 2>/dev/null
wait "$pid"
pid=
test ! -e "$CHALK_TEST_LAUNCH"
echo 'Chalk launcher search, small-screen navigation and activation passed.'
