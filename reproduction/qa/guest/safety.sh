#!/bin/sh
# Policy checks shared by fresh and expanded systems. Run on the QA guest.
. /mnt/guard.sh
work=$(mktemp -d /var/tmp/qa-safety.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
for svc in sshd inetd postfix dhcpcd rpcbind mdnsd xdm ntpd lpd; do
    grep -Fqx "$svc=NO" /etc/rc.conf || fail "Review $svc setting"
    if pgrep -x "$svc" >/dev/null; then fail "Unexpected process $svc"; fi
done
for family in inet inet6; do
    netstat -an -f "$family" >"$work/sockets"
    awk -v f="$family" '
        $1 ~ /^tcp/ && $NF=="LISTEN" {t++}
        $1 ~ /^udp/ {u++}
        END {print f, "TCP listeners",t+0,"UDP endpoints",u+0;exit (t>0 || u>0)}
    ' "$work/sockets"
done
cmp "$base/REVISION" "$state/current"
[ "$(stat -f %p /etc/master.passwd)" = 100600 ]
[ "$(stat -f %u /etc/master.passwd)" = 0 ]
[ "$(stat -f %p "$state/current")" = 100644 ]
if id -Gn student | grep -w wheel >/dev/null; then fail 'Unexpected administrator group'; fi
find "$base" "$state" /usr/local/bin/csupdate \
    \( ! -user root -o -perm -002 -o -perm -020 -o -perm -4000 -o -perm -2000 -o \( ! -type f ! -type d \) \) \
    -print >"$work/permissions"
if [ -s "$work/permissions" ]; then head -10 "$work/permissions"; fail 'Review protected tree'; fi
su -l student -c 'test ! -w /usr/local/bin/csupdate && test ! -w /var/db/netbsd-cs && test ! -w /var/db/netbsd-cs/current && test ! -w /usr/local/share/netbsd-cs/offline && test ! -r /etc/master.passwd'
find /usr/pkg -type f \( -perm -4000 -o -perm -2000 \) -print >"$work/setid"
echo "Package set-ID file count $(awk 'END{print NR+0}' "$work/setid")"
helper=/usr/pkg/libexec/dbus-daemon-launch-helper
: >"$work/expected-setid"
if pkg_info -e 'dbus-1.16.6nb2' >/dev/null; then
    # The package hook sets this mode after extracting the regular 0755 member.
    printf '%s\n' "$helper" >"$work/expected-setid"
    [ "$(stat -f '%u:%p' /usr/pkg/libexec)" = 0:40755 ] || fail 'Unexpected helper parent'
    [ "$(stat -f '%u:%Sg:%p:%l' "$helper")" = 0:dbus:104511:1 ] || fail 'Unexpected D-Bus helper permissions'
    [ "$(cksum -q -a SHA256 "$helper")" = af74e7f75038f7282163daac62818b51ac688eac0588219bf48965e01a3c8df9 ] || fail 'D-Bus helper changed'
fi
cmp "$work/setid" "$work/expected-setid" || fail 'Unexpected set-ID files in the package prefix'
if pgrep -x dbus-daemon >/dev/null; then fail 'Unexpected D-Bus daemon'; fi
cat "$work/setid"
rc=0
csupdate security >"$work/security" 2>&1 || rc=$?
awk '/^REVIEW/ {print}' "$work/security" >"$work/review"
if [ "$rc" -eq 1 ]; then
    printf 'REVIEW  Check package advisories or audit errors above.\n' >"$work/expected"
    cmp "$work/expected" "$work/review"
    grep -q '^Package ' "$work/security" || fail 'No package matches reported'
    echo 'Known optional package advisory warning present'
elif [ "$rc" -ne 0 ] || [ -s "$work/review" ]; then
    cat "$work/review"
    fail 'Unexpected security check result'
fi
grep -q '^OK .*kern.entropy.needed' "$work/security"
echo 'Service, socket, protection and access checks passed'
