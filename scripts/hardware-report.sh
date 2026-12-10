#!/bin/sh
set -eu
[ "$(uname -s)" = NetBSD ] || { echo 'Run on NetBSD' >&2; exit 1; }
uname -a
sysctl hw.model hw.ncpu hw.physmem64
printf '\nPCI devices:\n'
pcictl pci0 list || true
printf '\nNetwork interfaces:\n'
ifconfig -l
printf '\nDriver attachment diagnostics:\n'
dmesg | grep -Ei 'iwn|iwm|ath|wm[0-9]|drm|i915|acpi|thinkpad|firmware|pckbd|wsmouse' || true
