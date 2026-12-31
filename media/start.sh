#!/bin/sh
set -eu
base=$(CDPATH= cd "$(dirname "$0")" && pwd)
books=$base/library
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin
unset LD_PRELOAD LD_LIBRARY_PATH
if [ "$(id -u)" = 0 ]; then echo "Type exit to leave root. Run this as your desktop user."; exit 1; fi
player() {
    echo 'Player libraries have known security advisories. Only play trusted media.' >&2
    paths=$(find "$base/player/lib" -name '*.so*' | sed 's,/[^/]*$,,' | sort -u | paste -sd: -)
    export LD_LIBRARY_PATH="$base/player/lib:$paths:/usr/X11R7/lib"
    exec "$base/player/bin/mplayer" -noconfig all "$@"
}
if [ $# -eq 0 ]; then
    cat <<'END'

  NETBSD  /  READING ROOM                         Offline edition

  1   The NetBSD Guide              5   C Programming
  2   EliteDesk field notes         6   Interprocess Communication
  3   NetBSD Internals (historic)    7   Network Concepts
  4   UNIX at the Terminal          8   Network Programming

  m   NetBSD manual page            d   Play DVD title 1
  p   Other PDF                     v   Video file
  t   Text edition of UNIX          a   Player advisories
  q   Quit

  PDF keys   Space next    b back    / search    + zoom    q close
  Play trusted discs and files only. See a for known library issues.
  Movie      Space pause   arrows seek   f fullscreen   q close

END
    printf 'Enter choice [1] > '
    read -r choice || exit 0
    set -- "${choice:-1}"
fi
choice=$1
shift
case $choice in
1) file=$books/Guide.pdf ;;
2) exec less "$base/NETBSD.txt" ;;
3) file=$books/Internals.pdf ;;
4) file=$books/unix2/UNIX.pdf ;;
5) file=$books/bgc.pdf ;;
6) file=$books/bgipc.pdf ;;
7) file=$books/bgnet0.pdf ;;
8) file=$books/bgnet.pdf ;;
a) exec less "$base/advisories.txt" ;;
t) exec less "$books/unix2/UNIX.txt" ;;
m) printf 'Manual name (try afterboot, hier, pkg_info, mount or wm) > '
   read -r page
   case $page in ''|-*|*[!a-zA-Z0-9_.-]*) exit 1;; esac
   exec man "$page" ;;
d|dvd)
   title=${1:-1}
   case $title in *[!0-9]*) echo 'Use a title number'; exit 1;; esac
   device=${2:-/dev/rcd0d}
   if [ ! -r "$device" ]; then
      echo "Cannot read $device. Check the disc and permissions with ls -l /dev/*cd0*"
      exit 1
   fi
   player -vo x11 -zoom -dvd-device "$device" "dvd://$title" ;;
v|video|p|pdf)
   if [ $# -gt 0 ]; then file=$1; else
      printf 'Enter a file name in your home folder or an absolute path > '
      read -r file
      case $file in /*) ;; *) file=$HOME/$file;; esac
   fi
   case $file in /*) ;; *) file=$PWD/$file;; esac
   [ -f "$file" ] || { echo "Missing $file"; exit 1; }
   case $choice in v|video) player -vo x11 -zoom "$file";; esac ;;
test-player) player -vo null -ao null -frames 10 "$@" ;;
q) exit 0 ;;
*) echo 'Choose 1 through 8 or a menu letter'; exit 1 ;;
esac
exec "$base/pdf/mupdf-x11" "$file"
