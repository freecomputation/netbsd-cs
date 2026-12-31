#!/bin/sh
# The installer calls this only after sysinst has mounted the selected root.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin LC_ALL=C
umask 022
[ "$(id -u)" = 0 ] && [ -f /etc/netbsd-cs/INSTALL.SHA256 ] || exit 1
mount | grep -q ' on /targetroot type ' || exit 1
cd /targetroot
case "${1:-}" in
install)
    [ -x usr/bin/cc ] && [ -x usr/X11R7/bin/twm ] && [ -s etc/master.passwd ] || exit 1
    [ ! -e var/db/netbsd-cs ] && [ ! -L var/db/netbsd-cs ] || exit 1
    for dir in usr usr/local usr/local/share usr/local/share/netbsd-cs; do
        [ ! -L "$dir" ] || exit 1
        if [ ! -d "$dir" ]; then mkdir "$dir"; fi
    done
    base=usr/local/share/netbsd-cs/offline
    [ ! -e "$base" ] && [ ! -L "$base" ] || exit 1
    bytes=$(stat -f %z /amd64/offline.tar)
    available=$(df -kP usr/local/share/netbsd-cs | awk 'NR==2 {print $4}')
    case "$available" in ''|*[!0-9]*) echo 'Cannot determine target free space.' >&2; exit 1;; esac
    if [ "$available" -lt "$((bytes / 1024 + 1048576))" ]; then
        echo 'Insufficient room for the catalog and installed packages. Use a larger system partition.' >&2
        exit 1
    fi
    echo 'Copying the verified offline package catalog and courses.'
    progress -f /amd64/offline.tar tar -xpf - -C usr/local/share/netbsd-cs
    echo 'Checking the catalog and installing the foundation. This can take several minutes.'
    chroot /targetroot /bin/sh "/$base/bootstrap.sh" --fresh-sysinst
    ;;
rootcheck|accounts)
    [ -f var/db/netbsd-cs/foundation.lock ] || exit 1
    # Never copy password fields into the installer, its script or its logs.
    awk -F: -v mode="$1" '
        $2 == "" {empty++}
        length($2) > 12 && $2 !~ /^[!*]/ {
            if ($1 == "root" && $3 == 0) administrator++
            if ($3 >= 1000 && $3 < 60000 && $10 !~ /nologin$/) user++
        }
        END {
            if (mode == "rootcheck") exit administrator != 1
            if (empty || administrator != 1 || !user) {
                print "Account setup incomplete. Set both the root password and a password for an ordinary user."
                exit 1
            }
            print "Verified NetBSD-CS account setup."
        }' etc/master.passwd
    ;;
*) exit 2;;
esac
