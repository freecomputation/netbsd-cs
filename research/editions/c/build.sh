#!/bin/sh
set -eu
for f in copy cat ls machine calc edit shell; do
    cc -std=gnu99 -Wall -Wextra -g -o "$f" "$f.c"
done
cc -std=gnu99 -Wall -Wextra -g -o watch watch.c -lkvm
for f in dot tile; do
    cc -std=gnu99 -Wall -Wextra -g -I/usr/X11R7/include \
       -L/usr/X11R7/lib -Wl,-rpath,/usr/X11R7/lib \
       -o "$f" "$f.c" -lX11
done
