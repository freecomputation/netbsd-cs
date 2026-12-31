#!/bin/sh
# Installer /etc/rc. The installation medium stays read-only.
[ -f /etc/netbsd-cs/INSTALL.SHA256 ] && [ -f /amd64/offline.tar ] || exit 1
export PATH=/bin:/sbin:/usr/bin:/usr/sbin HOME=/tmp TMPDIR=/tmp SHELL=/bin/sh EDITOR=ed BLOCKSIZE=1k
umask 022
case $(sysctl -nx kern.consdev) in 002f000000000000) TERM=wsvt25;; *) TERM=vt220;; esac
export TERM
start() {
    set -eu
    cd /
    mount_tmpfs -m 1777 tmpfs /tmp
    mount_tmpfs -m 755 tmpfs /var
    # The stock translations have a different message table. Use the native
    # installer's built-in English catalog. Target sets retain all languages.
    mount_tmpfs -m 755 tmpfs /usr/share/sysinst/catalog
    mkdir -p /var/run /var/db /var/log /var/tmp /var/cache /var/empty /var/cron /var/spool /var/backups
    chmod 1777 /var/tmp
    mount -t ptyfs ptyfs /dev/pts
    hostname netbsd-cs.invalid
    printf '\nNetBSD-CS 11.1 amd64 | Offline installation candidate\n'
    echo 'Checking the installation files before disk selection. This may take several minutes.'
    cksum -a SHA256 -c /etc/netbsd-cs/INSTALL.SHA256
    echo 'Checks passed. Select the destination carefully and use Full installation.'
    echo 'Set the root password and use Add a user before finishing configuration.'
    echo 'Press Enter to start sysinst or type halt to power off.'
    IFS= read -r response
    [ -z "$response" ] || exit 0
    cd /tmp
    exec /usr/sbin/sysinst
}
(start) </dev/console >/dev/console 2>&1
result=$?
if [ "$result" != 0 ]; then
    echo 'Installer stopped. Check the media and the preceding messages.'
    echo 'Press Enter to power off.'
    read -r ignored </dev/console
fi
sync
exec /sbin/poweroff
