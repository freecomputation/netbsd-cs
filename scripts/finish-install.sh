#!/bin/sh
# Executed inside the freshly installed target by sysinst, before user setup.
set -eu
umask 022
export PATH=/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/usr/sbin:/bin:/sbin
[ "$(id -u)" = 0 ] && [ "$(uname -s)" = NetBSD ] || exit 1
cd /var/tmp/netbsd-cs
[ -x /usr/bin/cc ] && [ -x /usr/X11R7/bin/X ] || { echo 'Full installation with X11 required' >&2; exit 1; }
printf 'yes\n' | sh install-offline.sh --apply
# Populate the system account skeleton before sysinst creates users.
mkdir -p /etc/skel /usr/local/share/netbsd-cs
cp config/xinitrc /etc/skel/.xinitrc
chmod 644 /etc/skel/.xinitrc
cp config/emacs.el /etc/skel/.emacs
cp -R research /usr/local/share/netbsd-cs/
install -m 644 wallpaper.png /usr/local/share/netbsd-cs/wallpaper.png
install -m 644 config/render-wallpaper.py /usr/local/share/netbsd-cs/render-wallpaper.py
for d in algorithms architecture operating-systems languages mathematics formal-methods parallel-computing networking cryptography papers; do
    mkdir -p "/etc/skel/computation/$d"
done
for cmd in cc git gmake cmake nasm emacs wmaker maxima python3.13 lua5.4 ocaml sbcl rustc octave mpicc dot nmap sqlite3; do command -v "$cmd" >/dev/null || exit 1; done
printf '%s\n' 'int main(void) { return 0; }' > /var/tmp/netbsd-cs/smoke.c
cc -o /var/tmp/netbsd-cs/smoke /var/tmp/netbsd-cs/smoke.c
/var/tmp/netbsd-cs/smoke
python3.13 -c 'assert sum(range(10)) == 45'
rustc --version
mkdir -p /var/db/netbsd-cs
cp packages.lock /var/db/netbsd-cs/packages.lock
printf '%s\n' 'offline workstation installation complete' > /var/db/netbsd-cs/status
cd /
rm -rf /var/tmp/netbsd-cs
