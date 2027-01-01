# For an expendable, disconnected NetBSD-CS QEMU guest only.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin LC_ALL=C
umask 077
[ "${1:-}" = --disposable-guest ] && [ "$#" = 1 ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
[ "$(cat /mnt/QA_ID)" = 'netbsd-cs-disconnected-qa' ] || exit 2
mount | grep -q '/dev/cd0[a-z] on /mnt type cd9660' || exit 2
[ "$(id -u)" = 0 ] || exit 2
dmesg | grep -Fq 'wd0: <QEMU HARDDISK>' || { echo 'Expected the virtual test disk.' >&2; exit 2; }
# No non-loopback default route in this isolated installation.
if netstat -rn | awk '$1=="default" {found=1} END{exit !found}'; then exit 2; fi
base=/usr/local/share/netbsd-cs/offline
state=/var/db/netbsd-cs
[ -s "$state/foundation.lock" ] && [ -f "$base/REVISION" ] || exit 1
[ ! -e "$state/lock" ] && [ ! -L "$state/lock" ] || exit 1
(cd /mnt && cksum -a SHA256 -c SHA256 >/dev/null)
fail() { echo "$*" >&2; exit 1; }
packages() { pkg_info -e '*' | sort | cksum -q -a SHA256; }
