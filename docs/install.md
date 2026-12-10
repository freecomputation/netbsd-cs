# Installation and hardware validation

Start with the [complete installation walkthrough](../README.md#download-an-installation-image).
It provides actual compressed USB image downloads, verification, USB preparation,
installation, first login, Git provisioning, desktop setup, and update instructions.

## Hardware profiles

| System | Boot path | Status |
|---|---|---|
| ThinkPad T420, stock Lenovo BIOS | Legacy BIOS / MBR | Community development installation reported booting, networking and X11 working |
| ThinkPad X200, Libreboot | Existing GRUB to SeaBIOS or direct SeaBIOS | Physical validation outstanding |
| Other amd64 systems | BIOS | Compatibility not established |

Do not assume GPT, EFI, or a different Libreboot payload is supported just
because a BIOS image builds. Read [Libreboot instructions](libreboot.md) before
attempting the X200 route. Never flash firmware as part of installation.

## Troubleshooting

- No boot after installation: remove USB, select the internal disk, confirm BIOS
  mode matches the chosen bootblocks and partition scheme. Do not repartition
  until you know what failed. PXE fallback alone does not prove installation failed.
- No Wi-Fi: inspect interfaces with ifconfig -l; consult the matching driver
  manual and [network guide](network.md). Use Ethernet if available.
- Insufficient entropy: read https://man.netbsd.org/entropy.7 and verify with
  sysctl kern.entropy.needed as root. A reported zero indicates sufficient
  initialization. Do not paste public seeds or clear TPM contents.
- Desktop corruption: run csupdate graphics, try csupdate controls safe,
  restart Window Maker, and record whether glitches persist. Avoid arbitrary
  kernel or driver changes.
- Failed package operation: retain exact error output and check the package
  repository matches the installed ABI. Project rollback does not revert package
  transactions.

## Record validation

Run csupdate status, csupdate doctor, csupdate lab and csupdate graphics.
Test login/logout, native display resolution, keyboard, TrackPoint, audio,
battery, lid close/resume, Ethernet and Wi-Fi. Review logs for personal
identifiers and secrets before filing a [GitHub issue](https://github.com/freecomputation/netbsd-cs/issues/new).

Upstream guide: https://www.netbsd.org/docs/guide/en/chap-exinst.html
