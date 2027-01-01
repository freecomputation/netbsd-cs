#!/bin/sh
# Run once before guest shutdown and once after a cold boot without the installer.
. /mnt/guard.sh
check=/root/guest-qa-boot-check
[ ! -L "$check" ] || exit 2
if [ ! -e "$check" ]; then
    mkdir -m 700 "$check"
    cd "$check"
    dd if=/dev/urandom of=original bs=65536 count=64 2>/dev/null
    [ "$(stat -f %z original)" = 4194304 ]
    gzip -n -c original >file.gz
    packages >versions
    sysctl -n kern.boottime >time
    cksum -a SHA256 original file.gz versions time /netbsd "$state/current" "$state/foundation.lock" >SHA256
    cksum -a SHA256 -c SHA256 >/dev/null
    sync
    echo 'Cold boot check armed'
else
    [ -d "$check" ] && [ "$(stat -f %u "$check")" = 0 ] && [ "$(stat -f %p "$check")" = 40700 ]
    cd "$check"
    cksum -a SHA256 -c SHA256 >/dev/null
    [ "$(cat time)" != "$(sysctl -n kern.boottime)" ] || fail 'Cold boot required'
    [ "$(packages)" = "$(cat versions)" ] || fail 'Package set changed'
    gzip -t file.gz
    gzip -dc file.gz | cmp - original
    echo 'Cold boot verified kernel, revisions, package set, data and gzip round trip'
fi
