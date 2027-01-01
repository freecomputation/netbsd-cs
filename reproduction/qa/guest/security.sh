#!/bin/sh
# A fresh offline foundation guest, after the installer disk is removed.
. /mnt/guard.sh
[ "$(hostname)" = netbsd-cs.invalid ] || fail 'Review default hostname'
[ "$(sysctl -n kern.securelevel)" -ge 1 ]
[ "$(sysctl -n kern.entropy.needed)" = 0 ]
[ "$(sysctl -n security.curtain)" = 1 ]
for svc in sshd inetd postfix dhcpcd rpcbind mdnsd xdm ntpd lpd; do
    grep -Fqx "$svc=NO" /etc/rc.conf || fail "Review $svc setting"
    if pgrep -x "$svc" >/dev/null; then fail "Unexpected process $svc"; fi
done
awk -F: '
    $2=="" {n++}
    $3==0 && $1!="root" && $1!="toor" {unexpected++}
    length($2)>12 && $2!~/^[!*]/ {
        if ($3==0 && $1=="root") {admin++;a=$2}
        if ($3>=1000 && $3<60000 && $10!~/nologin$/) {user++;b=$2}
    }
    END {exit (n || unexpected || admin!=1 || user!=1 || a==b)}' /etc/master.passwd
[ "$(stat -f %u /etc/master.passwd)" = 0 ]
[ "$(stat -f %p /etc/master.passwd)" = 100600 ]
if id -Gn student | grep -w wheel >/dev/null; then fail 'Unexpected administrator group'; fi
cmp "$base/REVISION" "$state/current"
for family in inet inet6; do
    netstat -an -f "$family" | awk -v f="$family" '$1 ~ /^tcp/ && $NF=="LISTEN" {t++} $1 ~ /^udp/ {u++} END {print f, "TCP listeners",t+0,"UDP endpoints",u+0;exit (t>0)}'
done
csupdate security
printf 'Sorted package list SHA256 %s\n' "$(packages)"
echo 'Fresh system policy passed'
