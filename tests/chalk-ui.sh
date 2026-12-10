#!/bin/sh
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
case "$(uname -s)" in NetBSD) cc -std=c99 -Wall -Wextra -Werror -I/usr/X11R7/include config/chalk/ui.c -L/usr/X11R7/lib -lX11 -o "$tmp/ui";; *) cc -std=c99 -Wall -Wextra -Werror config/chalk/ui.c -lX11 -o "$tmp/ui";; esac
"$tmp/ui" --version | grep -F 'Chalk desktop components 0.1'
sh -n libexec/cs-ledger
sh -n libexec/cs-chalk-ui
bash -n config/chalk/ledger.bashrc
grep -Fq 'histappend' config/chalk/ledger.bashrc
grep -Fq 'Ledger' config/WMRootMenu
