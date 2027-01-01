#!/bin/sh
# Linux initramfs only. Never run on the build machine.
[ "$$" = 1 ] && [ "$(uname -s)" = Linux ] && [ -f /lc-qa ] || exit 2
export PATH=/sbin:/usr/sbin:/bin:/usr/bin HOME=/root LC_ALL=C
mount -t devtmpfs dev /dev
mount -t proc proc /proc
mount -t sysfs sys /sys
mkdir -p /dev/pts /dev/shm /run/sshd /root /usr/local/libexec
mount -t devpts -o mode=620,ptmxmode=666 devpts /dev/pts
exec </dev/console >/dev/console 2>&1
checks() {
    set -eu
    # This diskless guest starts fresh on every boot. Keep APK signature checks.
    apk --no-progress --no-network --no-cache --repositories-file /dev/null \
        --force-non-repository add /repo/*.apk
    adduser -D -s /bin/sh lctest
    sed -i 's/^lctest:[^:]*:/lctest:x:/' /etc/shadow
    mkdir -p /home/lctest/lc /home/lctest/.ssh
    tar -xf /lc.tar -C /home/lctest/lc
    mv /enable.pub /home/lctest/.ssh/authorized_keys
    chmod 700 /home/lctest/.ssh
    chmod 600 /home/lctest/.ssh/authorized_keys /server-key
    chown -R lctest:lctest /home/lctest
    ip link set lo up
    su -s /bin/sh lctest -c 'cd /home/lctest/lc && make test'
    echo LC-GUEST-CONTRACT-PASS
    install -m 755 /home/lctest/lc/lc-guest /usr/local/libexec/lc-guest
    rc=0
    /usr/local/libexec/lc-guest </dev/null >/dev/null 2>&1 || rc=$?
    test "$rc" = 77
    echo LC-GUEST-PRIVILEGE-PASS
    depmod -a
    modprobe virtio_pci
    modprobe virtio_net
    ip link set eth0 up
    ip addr add 192.0.2.2/30 dev eth0
    /usr/sbin/sshd -t -f /sshd.conf
    /usr/sbin/sshd -f /sshd.conf -e
    echo LC-GUEST-READY
}
( checks )
result=$?
if [ "$result" != 0 ]; then echo "LC-GUEST-FAILED $result"; poweroff -f; exit 1; fi
while read -r op; do
    case "$op" in
        halt) break;;
        check) ip addr show eth0;;
    esac
done
poweroff -f
