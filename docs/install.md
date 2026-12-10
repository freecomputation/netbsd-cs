# X200 installation and validation

Target: ThinkPad X200, Core 2-era amd64, Libreboot with SeaBIOS. Exact WLAN device and firmware remain unknown.

1. Back up all data. Download the official NetBSD 11.1 amd64 BIOS installation image from https://cdn.netbsd.org/pub/NetBSD/images/11.1/ and verify it against upstream checksums obtained independently. Decompress it before writing to a USB device. Confirm the destination by device size and model; writing to the wrong disk destroys data.
2. Follow [Libreboot instructions](libreboot.md), then boot USB from SeaBIOS. Test hardware detection before partitioning. Use sysinst and explicitly select your intended target disk. Include compiler and X11 sets.
3. Create a non-root account, set your own credentials, and leave unnecessary services disabled. Use wired Ethernet if wireless is not working.
4. Copy the repository to the system, inspect scripts and package manifests, and use the README provisioning commands. Keep root and user configuration separate.
5. Run scripts/hardware-report.sh locally. Review output for identifiers before sharing it.
6. Test graphics at native resolution, keyboard, TrackPoint, audio, battery, suspend/resume, Ethernet and WLAN. Consult the matching NetBSD driver manual rather than assuming a specific adapter.

Do not flash firmware, enable remote login or change disk layout via any project provisioning script.

Upstream guide: https://www.netbsd.org/docs/guide/en/chap-exinst.html
