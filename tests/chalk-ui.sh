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

# Exercise real history persistence, not just configuration syntax.
mkdir "$tmp/ledger-home"
HOME="$tmp/ledger-home" bash --noprofile --norc -c '
    source config/chalk/ledger.bashrc
    set -o history
    history -s "ledger-history-regression-unique"
    _ledger_sync_history
'
test -f "$tmp/ledger-home/.netbsd-cs-ledger/history"
grep -Fxq 'ledger-history-regression-unique' "$tmp/ledger-home/.netbsd-cs-ledger/history"
HOME="$tmp/ledger-home" bash --noprofile --norc -c '
    source config/chalk/ledger.bashrc
    history -r "$HISTFILE"
    history | grep -q ledger-history-regression-unique
'
