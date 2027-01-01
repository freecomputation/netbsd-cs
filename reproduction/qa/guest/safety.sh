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
[ "$(stat -f %Lp /etc/master.passwd)" = 600 ]
[ "$(stat -f %u /etc/master.passwd)" = 0 ]
[ "$(stat -f %Lp "$state/current")" = 644 ]
if id -Gn student | grep -w wheel >/dev/null; then fail 'Unexpected administrator group'; fi
find "$base" "$state" /usr/local/bin/csupdate \
    \( ! -user root -o -perm -002 -o -perm -020 -o -perm -4000 -o -perm -2000 -o \( ! -type f ! -type d \) \) \
    -print >"$work/permissions"
if [ -s "$work/permissions" ]; then head -10 "$work/permissions"; fail 'Review protected tree'; fi
su -l student -c 'test ! -w /usr/local/bin/csupdate && test ! -w /var/db/netbsd-cs && test ! -w /var/db/netbsd-cs/current && test ! -w /usr/local/share/netbsd-cs/offline && test ! -r /etc/master.passwd'
find /usr/pkg -type f \( -perm -4000 -o -perm -2000 \) -print >"$work/setid"
echo "Package set-ID file count $(awk 'END{print NR+0}' "$work/setid")"
sort "$work/setid"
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
