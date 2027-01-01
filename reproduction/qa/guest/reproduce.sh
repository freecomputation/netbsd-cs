#!/bin/sh
# Only on the installed test guest, using a second, read-only drive.
. /mnt/guard.sh
cmp "$base/REVISION" /mnt/revision
cmp "$state/current" /mnt/revision
test -s /mnt/raw.SHA256
test -f "$base/dist/build/native/repeat.sh"
[ "$(pkg_info -e '*' | wc -l)" -eq 46 ]
! pkg_info -e 'python313-[0-9]*' >/dev/null
! pkg_info -e 'gnupg2-[0-9]*' >/dev/null
before=$(packages)
path=/var/tmp/installer-test
mkdir -m 755 "$path"
mount -t ffs -o ro,noexec,nosuid,nodev /dev/sd0a "$path"
trap 'umount "$path" && rmdir "$path"' EXIT
trap 'exit 1' HUP INT TERM
mount | grep -F '/dev/sd0a on /var/tmp/installer-test type ffs' | grep -F 'read-only'
cmp "$path/amd64/rebuild/REVISION" /mnt/revision
cmp "$path/amd64/rebuild/recover.py" "$base/dist/build/native/recover.py"
df -h /home/student
su -l student -c 'sh /mnt/student-repeat.sh'
[ "$before" = "$(packages)" ]
cmp "$state/current" /mnt/revision
csupdate security
echo 'Rebuild passed with the original 46 package versions and unchanged security checks'
