# Installation and hardware validation

Use the [native build](integrated.md) and a blank test disk. This candidate targets NetBSD 11.1 amd64, PC BIOS and SeaBIOS. The installer performs a fresh installation. It cannot preserve an existing operating system or recover a mistaken disk selection.

## First test in QEMU

Verify the image digest against a separately trusted record. Use a private, empty directory with the raw image named `netbsd-cs.img`. Run as a regular user with QEMU installed. Allow space for the sparse disk to grow. The following example uses a 48 GiB virtual destination and exposes no network adapters, host directories or physical drives.

```sh
umask 077
test -f netbsd-cs.img && test ! -L netbsd-cs.img || exit 1
test ! -e target.raw && test ! -L target.raw || exit 1
qemu-img create -f raw target.raw 48G
qemu-system-x86_64 -machine pc -accel tcg -cpu max -m 3072 \
    -nic none -no-reboot -serial stdio -monitor none \
    -object rng-random,filename=/dev/urandom,id=rng0 \
    -device virtio-rng-pci,rng=rng0 \
    -drive file=target.raw,format=raw,if=ide,index=0 \
    -drive file=netbsd-cs.img,format=raw,if=none,id=usb,snapshot=on \
    -device qemu-xhci,id=xhci \
    -device usb-storage,bus=xhci.0,drive=usb,bootindex=1,removable=true
```

1. Use the normal graphical console or choose the second boot option for serial at 115200 baud. Wait for the installation file checks. Exit here if any check fails. The installer uses temporary writable directories and its built-in English menus.
2. Press Enter to start sysinst. Choose the fresh installation. Confirm the destination by model and size. In this example it is the 48 GiB QEMU disk. The USB medium must be absent from the choices. If the layout differs, stop and investigate. The default at both destructive confirmations should be No.
3. Select GUID Partition Table on the blank target, confirm the geometry and examine the default partition sizes. Check the FFSv2 partition has space for the complete catalog, compiler, X11 and packages. Review the final confirmation before writing. Keep the boot block console consistent with the chosen console.
4. Select **Full installation**. Allow the release sets to unpack and complete certificate and device setup. Continue at the prompt. The installer copies several GiB of offline content and verifies the foundation. Slow disks and software emulation can take considerable time.
5. Supply entropy if requested. Set a unique root password. Choose **Add a user**, choose an ordinary account name, leave wheel membership at No unless deliberately administering from that account, choose a shell and set a different password. No login or password is supplied by the image. The account check must reject incomplete setup and offer a return to configuration.
6. Finish configuration, acknowledge the completion message and exit the installer. Wait for shutdown. Remove the USB medium. For QEMU use only the target disk on the next boot.

```sh
qemu-system-x86_64 -machine pc -accel tcg -cpu max -m 3072 \
    -nic none -no-reboot -serial stdio -monitor none \
    -object rng-random,filename=/dev/urandom,id=rng0 \
    -device virtio-rng-pci,rng=rng0 \
    -drive file=target.raw,format=raw,if=ide,index=0
```

## Verify a cold boot

As the ordinary user, confirm the home directory contains `START-HERE.txt` and `computation`. Check `id -Gn` for the intended groups. Run the first-boot test before installing any additional packages. Use `csupdate read` to browse the books.

```sh
sh /usr/local/share/netbsd-cs/offline/dist/tests/installed.sh
csupdate status
csupdate doctor
csupdate security
csupdate offline
csupdate offline guide 'linear algebra'
csupdate lab --list
csupdate lab
csupdate read unix
csupdate read cwork
csupdate read apue
```

Expect the pinned revision, the foundation profile and 20 passing experiments with no missing tools. The subject search should include BLAS and LAPACK. Check the [base system](base-check.md) before making changes.

### Test graphics with the protections enabled

The installed disk keeps normal boot as the default. On standard QEMU VGA, choose **Boot with BIOS framebuffer for X11 (1024x768)** from the installed boot menu. This fourth choice switches to the PC display for one boot, even if the menu appeared on serial. The boot loader sets a video mode before the kernel starts. Xorg can then use the `wsfb` framebuffer driver at securelevel 1. The plain VGA path can report `no screens found` when the Xorg VESA driver cannot access the device directly.

Log in at the graphical console as the ordinary user and run `startx`. Move the mouse into xterm. Check `/sbin/sysctl kern.securelevel`, `xdpyinfo | grep dimensions` and `csupdate lab paths paging threads`. Expect level 1, 1024 by 768 pixels and three passes. Hold the left mouse button on the bare background and select **Exit** in twm. Check the console for a clean X server exit. The workstation profile uses Window Maker instead.

If the display lacks this mode, return to normal boot and consult `man 8 boot` and `/var/log/Xorg.0.log`. From the BIOS boot prompt `vesa list` shows supported modes. Hardware with a native graphics driver may already work on normal boot. Leave securelevel and the memory protections enabled. A serial test alone cannot qualify graphics.

### Check administrative operations

Log out and log in as root at the **guest** console. Check for no outstanding entropy requirement, securelevel at least 1, the configured memory protections and no unexpected external listeners. Confirm that a regular user cannot change packages, revision pointers or the offline catalog.

```sh
csupdate security
csupdate verify-base
csupdate offline verify
pkg_info -e '*' | LC_ALL=C sort | cksum -a SHA256
csupdate offline show workstation | less
```

Test that a signed upgrade without a configured trust policy fails before network access. After any [revision switch](updates.md), repeat `csupdate status` and `csupdate lab paging` as the ordinary user. Confirm that a warned profile stops without the explicit acknowledgement, then recheck the package set. Test the optional profiles on separate disposable copies of the powered-off disk. On a workstation test copy, check `csupdate doctor`, `csupdate lab --all` as an ordinary user and `csupdate security` as root. Review the expected advisory matches. Power down, cold boot again and recheck the profile and lab results.

## Physical trials

| System | Scope |
|---|---|
| EliteDesk | Development host. Use a separate spare disk and local console for installation testing. |
| ThinkPad T420 with stock BIOS | Earlier community development installation reported working. Repeat with this candidate. |
| Libreboot ThinkPad X200 | Physical trial outstanding. Read the [boot contract](libreboot.md) and verify the payload first. |
| UEFI-only systems | Outside the current BIOS test scope. |

Back up and verify restoration first. Disconnect the daily disk. Use an expendable USB device large enough for the 7 GiB raw image. Confirm its identity and actual size independently. A raw image writer overwrites the entire selected device. Use the [NetBSD installation media guide](https://www.netbsd.org/docs/guide/en/chap-inst-media.html), write the verified raw image to the intended USB device and verify the written image before booting. Never flash firmware as part of installation.

Record the image digest, revision, firmware boot path, storage layout, graphics and input, network hardware, suspend and resume, recovery boot, observed errors and the exact tests passed. Keep credentials, serial numbers, wireless names and private addressing out of the report. Retain stock GENERIC and verified recovery media. An aborted installation can leave a partial disk. Start again only after rechecking the blank target.
