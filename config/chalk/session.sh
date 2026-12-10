#!/bin/sh
# Stable per-user session entry point. No dependency on csupdate or its revision.
state="$HOME/.netbsd-cs-chalk"
base="$HOME/computation/operating-systems/chalk-builds"
if [ -f "$state/selected" ] && IFS= read -r build < "$state/selected"; then
    case "$build" in
        build.*)
            case "$build" in
                *[!A-Za-z0-9._-]*) ;;
                *)
                    binary="$base/$build/install/bin/wmaker"
                    if [ -x "$binary" ] && [ -f "$base/$build/BUILT" ]; then
                        # The optional first-party panel is started only after the user opts in.
                        panel_pid=
                        if [ -f "$state/ui-enabled" ] && [ -x "$state/ui" ]; then
                            "$state/ui" panel &
                            panel_pid=$!
                        fi
                        rc=0
                        "$binary" || rc=$?
                        if [ -n "$panel_pid" ]; then kill "$panel_pid" 2>/dev/null || :; wait "$panel_pid" 2>/dev/null || :; fi
                        [ "$rc" -ne 0 ] || exit 0
                        echo 'Chalk exited unsuccessfully; starting stock Window Maker.' >&2
                    fi
                    ;;
            esac
            ;;
    esac
fi
exec /usr/pkg/bin/wmaker
