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
                        "$binary" && exit 0
                        echo 'Chalk exited unsuccessfully; starting stock Window Maker.' >&2
                    fi
                    ;;
            esac
            ;;
    esac
fi
exec /usr/pkg/bin/wmaker
