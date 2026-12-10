#!/bin/sh
set -eu
[ "$(id -u)" != 0 ] || { echo 'Run as your regular user' >&2; exit 1; }
umask 077
for subject in algorithms architecture operating-systems languages mathematics formal-methods parallel-computing networking cryptography papers; do
    mkdir -p "$HOME/computation/$subject"
done
if [ ! -e "$HOME/.xinitrc" ] && [ ! -L "$HOME/.xinitrc" ]; then
    (set -C; printf '%s\n' '#!/bin/sh' 'exec /usr/pkg/bin/wmaker' > "$HOME/.xinitrc")
    chmod 700 "$HOME/.xinitrc"
fi
printf 'Workspace: %s\n' "$HOME/computation"
printf 'Use startx after confirming Window Maker and X11 are installed.\n'
