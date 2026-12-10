# X200 boot contract

Reference system: existing Libreboot ThinkPad X200, amd64, with GRUB and/or SeaBIOS.

- If firmware starts in GRUB, choose its existing Load SeaBIOS payload entry (if provided).
- If SeaBIOS is already the primary payload, select the USB from its boot menu (often Esc).
- Use upstream NetBSD amd64 BIOS installation media and install its native BIOS bootloader onto the intended disk.
- If only bare-metal GRUB is present, stop: this profile does not yet cover that firmware configuration. Identify the ROM release and payloads before considering any change.
- Never flash ROMs, rewrite CBFS or replace firmware from the installer.
- Direct NetBSD kernel boot in coreboot GRUB is unreliable, unlike Linux. BIOS-hosted GRUB chainloading is a different case.
- Newer UEFI-based Libreboot setups require a separate EFI validation path.

## Release gates

1. Boot BIOS media on an emulated Core 2-class system.
2. Install to an empty virtual disk; remove USB and boot the disk.
3. On the physical X200, verify firmware GRUB to SeaBIOS handoff (if applicable), USB boot and installed disk boot.
4. Validate graphics, keyboard, TrackPoint, Wi-Fi, Ethernet and suspend. Keep recovery media.

No direct GRUB boot or physical hardware verification is claimed.

References:
- https://libreboot.org/docs/bsd/
- https://libreboot.org/news/libreboot2610.html
- https://cdn.netbsd.org/pub/NetBSD/images/11.1/
