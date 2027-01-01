#!/bin/sh
# Called in the new sysinst target only. Never run on a development host.
set -eu
umask 022
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin HOME=/root LC_ALL=C
state=/var/db/netbsd-cs
base=/usr/local/share/netbsd-cs/offline
[ "${1:-}" = --fresh-sysinst ] && [ "$#" = 1 ] || exit 2
[ "$(id -u)" = 0 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 1
[ ! -e "$state" ] && [ ! -L "$state" ] && [ -f "$base/REVISION" ] || exit 1
[ -x /usr/bin/cc ] && [ -x /usr/X11R7/bin/X ] && [ -x /usr/X11R7/bin/twm ] || { echo 'Choose Full installation including X11.' >&2; exit 1; }
cd "$base"
# Lock the factory empty root password before prompting for credentials.
awk -F: '$1=="root" && $2=="" {ok++} END {exit ok!=1}' /etc/master.passwd
(umask 077; set -C; sed 's/^root::/root:*:/' /etc/master.passwd > /etc/master.cs)
pwd_mkdb -p /etc/master.cs
mkdir "$state"
cksum -q -a SHA256 SHA256 > "$state/catalog.sha256"
sh dist/libexec/cs-offline install foundation
sh dist/libexec/cs-deploy "$base/dist" "$(cat REVISION)" media
cat >>/etc/rc.conf <<'EOF'

# NetBSD-CS offline defaults. Assign a unique name before enabling networking.
hostname=netbsd-cs.invalid
dhcpcd=NO
inetd=NO
postfix=NO
sshd=NO
rpcbind=NO
mdnsd=NO
xdm=NO
ntpd=NO
lpd=NO
securelevel=1
EOF
printf '\n127.0.0.1\tnetbsd-cs.invalid netbsd-cs\n::1\t\tnetbsd-cs.invalid netbsd-cs\n' >>/etc/hosts
cat >>/etc/sysctl.conf <<'EOF'

# NetBSD-CS workstation protections
security.curtain=1
security.pax.aslr.enabled=1
security.pax.aslr.global=1
security.pax.mprotect.enabled=1
security.pax.mprotect.global=1
kern.coredump.setid.dump=0
net.inet.ip.forwarding=0
net.inet6.ip6.forwarding=0
EOF
# Allow wsfb on BIOS systems without a native graphics driver. Keep the
# default boot, single-user entry, prompt and their existing numbers intact.
if [ -f /boot.cfg ] && [ ! -L /boot.cfg ] && grep -Fxq 'default=1' /boot.cfg && [ "$(grep -c '^menu=' /boot.cfg)" = 3 ]; then
    printf '\n%s\n' 'menu=Boot with BIOS framebuffer for X11 (1024x768):rndseed /var/db/entropy-file;consdev pc;vesa 1024x768x32;boot' >>/boot.cfg
fi
cp WELCOME.txt /etc/skel/START-HERE.txt
cp WELCOME.txt /root/START-HERE.txt
install -d -m 755 /usr/pkg/etc/pkgin
printf '%s\n' 'https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All' > /usr/pkg/etc/pkgin/repositories.conf
printf '%s\n' 'foundation installed' > "$state/status"
echo 'NetBSD-CS ready for account setup. Set a root password and add your ordinary user.'
