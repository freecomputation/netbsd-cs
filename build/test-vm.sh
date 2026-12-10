#!/bin/sh
set -eu
[ "$#" -eq 2 ] || { echo 'usage: test-vm.sh installer.img new-test-disk.qcow2' >&2; exit 2; }
[ -f "$1" ] && [ ! -e "$2" ] && [ ! -L "$2" ] || exit 1
case "$1:$2" in *,*) echo 'Comma in filename not supported' >&2; exit 2;; esac
qemu-img create -f qcow2 "$2" 24G
exec qemu-system-x86_64 -machine pc -cpu core2duo -smp 2 -m 2048 \
    -drive "file=$1,format=raw,if=ide,readonly=on" \
    -drive "file=$2,format=qcow2,if=ide" -boot c -nic none
