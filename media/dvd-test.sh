set -eu
sh build/prepare-vm.sh
export PATH=/usr/pkg/bin:/usr/pkg/sbin:$PATH
printf '%s\n' mplayer >packages/core.txt
sh build/offline-bundle.sh --disposable-vm "$PWD/cache" >cache.log 2>&1 || { tail -60 cache.log; exit 1; }
cp packages/core.txt cache/requested.txt
cd cache
rm install-offline.sh workspace.sh SHA256
! grep -Ei '^(windowmaker|wmaker|chalk)-' packages.lock || exit 1
wc -l packages.lock
du -sh All
for f in All/*.tgz; do pkg_info -Q LICENSE "$PWD/$f" | sed "s|^|$f |"; done >licenses.txt
cd ..
command -v mplayer
if grep -Ei '^libdvdcss-' cache/packages.lock; then exit 1; fi
mplayer -vo help || :
mplayer -ao help || :
mplayer -noconfig all -vo null -ao null -frames 10 -dvd-device "$PWD/disc.iso" dvd://1 >play.log 2>&1 || { tail -50 play.log; exit 1; }
tail -30 play.log
cp disc.iso test.mpg cache/
ftp -o vulns.gz https://cdn.NetBSD.org/pub/NetBSD/packages/vulns/pkg-vulnerabilities.gz
gzip -dc vulns.gz >cache/pkg-vulnerabilities
printf 'PKGVULNDIR=%s/cache\n' "$PWD" >/tmp/conf
pkg_admin check-pkg-vulnerabilities cache/pkg-vulnerabilities
if ! pkg_admin -C /tmp/conf audit-batch cache/packages.lock >cache/advisories.txt 2>&1; then
  grep '^Package .* has a' cache/advisories.txt
fi
tar cf cache.tar cache
