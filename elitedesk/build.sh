#!/usr/bin/env bash
set -euo pipefail
mkdir -p kit/lab dist
cat >kit/lab/relay.c <<'C'
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <stdlib.h>

static void fail(const char *why) { perror(why); exit(EXIT_FAILURE); }

int main(void)
{
    int fd[2], status;
    char buf[128];
    if (pipe(fd) < 0) fail("pipe");
    pid_t child = fork();
    if (child < 0) fail("fork");
    if (child == 0) {
        close(fd[0]);
        if (dup2(fd[1], STDOUT_FILENO) < 0) _exit(126);
        if (fd[1] != STDOUT_FILENO) close(fd[1]);
        execl("/bin/echo", "echo", "hello from the child", (char *)NULL);
        _exit(127);
    }
    close(fd[1]);
    for (;;) {
        ssize_t n = read(fd[0], buf, sizeof buf);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) fail("read");
        if (!n) break;
        if (fwrite(buf, 1, (size_t)n, stdout) != (size_t)n) fail("fwrite");
    }
    close(fd[0]);
    while (waitpid(child, &status, 0) < 0)
        if (errno != EINTR) fail("waitpid");
    if (fflush(stdout) != 0) fail("fflush");
    return WIFEXITED(status) ? WEXITSTATUS(status) : EXIT_FAILURE;
}
C
cat >kit/lab/Makefile <<'MAKE'
all: relay
relay: relay.c
	$(CC) -std=c99 -Wall -Wextra -g -O0 -o relay relay.c
check: relay
	./relay > actual
	printf '%s\n' 'hello from the child' | cmp - actual
	rm actual
trace: relay
	ktrace -i -f relay.trace ./relay
	kdump -f relay.trace | more
clean:
	rm -f relay relay.trace actual
MAKE
cat >kit/lab/network.sh <<'SH'
#!/bin/sh
echo 'Attached network interfaces'
ifconfig -l
echo 'USB vendor and product IDs'
usbdevs -v || echo 'Run usbdevs -v as root if access was denied.'
echo 'Kernel attachment messages'
dmesg | grep -Ei 'netgear|ethernet|wireless|802\.11|ugen[0-9]|^wm[0-9]|realtek|mediatek|ralink' || :
echo 'A USB device listing alone does not confirm Wi-Fi support.'
SH
cat >kit/lab/README <<'TXT'
APUE | Lab 01   File descriptors, processes and IPC
Run make check, then make trace. Read man 2 pipe, man 2 dup2, man 2 fork
and man 2 wait. Find the exec call and the final zero-byte read in kdump.
1. Change the buffer length to 3. How many reads transfer 21 bytes?
2. Change /bin/echo to a missing path. Check ./relay and echo $?.
3. Why would keeping the parent's write end open prevent EOF?
4. Restore the original and step through the parent using gdb ./relay.
Use make clean to remove generated files. Work as a regular user.
For hardware identification run sh network.sh locally. USB and kernel
output can contain serial numbers and MAC addresses. Share only the
adapter model and vendor/product numbers.
TXT
make -C kit/lab check
make -C kit/lab clean
if [ "${1:-}" = --lab-only ]; then exit; fi
git archive --format=tar.gz --prefix=netbsd-cs/ HEAD >kit/source.tgz
cat >dist/README.txt <<'TXT'
NetBSD-CS · HP EliteDesk 800 G1 · UNIX programming lab

Experimental amd64 DVD installer. Includes the NetBSD 11.1 installation sets,
original C lab, network diagnostics and NetBSD-CS source snapshot. The lab
runs offline. The optional Chalk desktop and package installation require
network access. No automatic disk changes or custom wireless driver.
Unsigned build. Physical hardware, Wi-Fi and full installation unverified.

1. Check SHA512 before use. Burn the ISO as a DVD image or attach as a VM
   optical drive. Raw USB writing of this optical image is unverified.
2. Back up first. Boot via HP F9. Check the destination disk before partitioning.
   Select Full installation and use the DVD for sets. Create a regular user.
3. Reboot from disk. Reinsert DVD. As root run mount -t cd9660 -o ro /dev/cd0a /mnt
   if the DVD is cd0. As your regular user run:

       cd ~
       sh /mnt/apue/start.sh
       cd ~/apue
       make trace

4. Run sh network.sh for adapter details. If wm0 appears, connect Ethernet
   and use the installer network setup or run dhcpcd wm0 as root for DHCP.
   NETGEAR A8000 (0846:9060) has no confirmed NetBSD 11.1 driver. Plan on Ethernet.
5. Optional desktop setup with networking and Git available:

       cd ~
       git clone https://github.com/freecomputation/netbsd-cs.git netbsd-cs-apue
       cd netbsd-cs-apue
TXT
echo "       git checkout --detach $(git rev-parse HEAD)" >>dist/README.txt
echo '       sh install.sh --plan' >>dist/README.txt
echo 'Review README.md and the plan before applying any system changes.' >>dist/README.txt
cp dist/README.txt kit/README.txt
cat >kit/start.sh <<'SH'
#!/bin/sh
set -eu
[ "$(id -u)" != 0 ] || { echo 'Use your regular user account.'; exit 1; }
cd "$(dirname "$0")"
mkdir "$HOME/apue" || { echo 'Cannot create ~/apue. Existing files left alone.'; exit 1; }
cp lab/* "$HOME/apue/"
cd "$HOME/apue"
make check
cat README
SH
sh -n kit/start.sh
bmake -C kit/lab check
bmake -C kit/lab clean
iso=dist/NetBSD-CS-11.1-amd64-EliteDesk-800G1-APUE.iso
curl -fL --retry 3 --proto '=https' https://cdn.netbsd.org/pub/NetBSD/images/11.1/NetBSD-11.1-amd64-dvd.iso -o upstream.iso
echo '822b23155dbd52935add2e7086085adf733a0cf86dfef7a7d540f36d241c4e8d8a04bf099ba62a2f7ab2bfea795cfb458ccff4c65fa4fa68ab26e9a784d23629  upstream.iso' | sha512sum -c -
xorriso -indev upstream.iso -report_el_torito plain
# The pinned makefs DVD has hidden boot extents. Copy them verbatim.
dd if=upstream.iso of=bios.img bs=2048 skip=532 count=1540
dd if=upstream.iso of=efi.img bs=2048 skip=20 count=512
xorriso -indev upstream.iso -outdev "$iso" -boot_image any discard \
    -map kit /apue -map bios.img /apue/bios.img -map efi.img /apue/efi.img \
    -boot_image any cat_path=/boot.catalog -boot_image any bin_path=/apue/bios.img \
    -boot_image any emul_type=no_emulation -boot_image any load_size=2048 \
    -boot_image any next -boot_image any efi_path=/apue/efi.img -commit
xorriso -indev "$iso" -report_el_torito plain > catalog
cat catalog
grep -q BIOS catalog
xorriso -osirrox on -indev "$iso" -extract /apue check-kit
cmp bios.img check-kit/bios.img
cmp efi.img check-kit/efi.img
diff -r -x bios.img -x efi.img kit check-kit
test "$(stat -c %s "$iso")" -lt 2147483648
sudo apt-get install -y tesseract-ocr
probe() {
    local mode=$1
    shift
    { for i in 1 2 3 4; do sleep 15; echo "screendump $PWD/$mode$i.ppm"; done; sleep 2; echo quit; } |
        timeout 100 qemu-system-x86_64 -m 1536 -nic none -display none -monitor stdio -boot d -cdrom "$iso" "$@" > "$mode.log"
    for shot in "$mode"*.ppm; do tesseract "$shot" stdout 2>/dev/null; done > "$mode.txt"
    cat "$mode.txt"
    grep -Eiq 'NetBSD|sysinst|installation language' "$mode.txt"
}
probe bios
echo 'QEMU optical boot detected via BIOS.' >>dist/README.txt
if grep -q UEFI catalog; then
    cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
    probe efi -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd
    echo 'QEMU optical boot detected via UEFI.' >>dist/README.txt
else
    echo 'Legacy BIOS optical boot only. No EFI entry detected.' >>dist/README.txt
fi
cd dist
sha512sum *.iso README.txt >SHA512
