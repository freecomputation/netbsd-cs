#!/bin/sh
set -eu
src=$(CDPATH= cd "$(dirname "$0")" && pwd)
output=$1
shift
if [ "$(uname -s)" = NetBSD ]; then
    # Use the installed pkgsrc Pango and the native X11 development sets.
    # This also works on workstations that have no pkg-config installed.
    cc -std=c99 -Wall -Wextra -Werror "$@" \
        -I/usr/pkg/include -I/usr/pkg/include/pango-1.0 -I/usr/pkg/include/cairo \
        -I/usr/pkg/include/glib-2.0 -I/usr/pkg/lib/glib-2.0/include \
        -I/usr/pkg/include/harfbuzz -I/usr/X11R7/include \
        "$src/ui.c" -o "$output" \
        -L/usr/pkg/lib -Wl,-rpath,/usr/pkg/lib -L/usr/X11R7/lib -Wl,-rpath,/usr/X11R7/lib \
        -lpangocairo-1.0 -lpango-1.0 -lgobject-2.0 -lglib-2.0 -lcairo -lX11
else
    # pkg-config emits compiler and linker arguments separated by spaces.
    flags=$(pkg-config --cflags --libs x11 pangocairo cairo-xlib)
    cc -std=c99 -Wall -Wextra -Werror "$@" "$src/ui.c" $flags -o "$output"
fi
