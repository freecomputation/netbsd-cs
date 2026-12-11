#!/bin/sh
set -eu
src=$(CDPATH= cd "$(dirname "$0")" && pwd)
output=$1
shift
if [ "$(uname -s)" = NetBSD ]; then
    PKG_CONFIG_PATH="/usr/pkg/lib/pkgconfig:/usr/pkg/share/pkgconfig:/usr/X11R7/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
    export PKG_CONFIG_PATH
    set -- -I/usr/X11R7/include -L/usr/X11R7/lib -Wl,-rpath,/usr/X11R7/lib -Wl,-rpath,/usr/pkg/lib "$@"
fi
# pkg-config emits compiler and linker arguments separated by spaces.
flags=$(pkg-config --cflags --libs x11 pangocairo cairo-xlib) || {
    echo 'Install the NetBSD-CS font packages (pkgconf and pango) and the X11 development sets.' >&2
    exit 1
}
cc -std=c99 -Wall -Wextra -Werror "$@" "$src/ui.c" $flags -o "$output"
