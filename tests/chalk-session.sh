#!/bin/sh
set -eu
sh -n config/chalk/session.sh
sh -n libexec/cs-chalk-session
# Test session transformation with the exact awk expressions used by enable.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
awk '
    /^[[:space:]]*exec[[:space:]]+(\/usr\/pkg\/bin\/)?wmaker[[:space:]]*$/ { print "exec \"$HOME/.netbsd-cs-chalk/session\""; next }
    { print }
' config/xinitrc > "$tmp/session"
grep -Fx 'exec "$HOME/.netbsd-cs-chalk/session"' "$tmp/session"
sh -n "$tmp/session"
if [ "$(id -u)" != 0 ]; then
    mkdir "$tmp/home"
    HOME="$tmp/home" sh libexec/cs-chalk-session "$(pwd)" status "" | grep -q 'stock Window Maker'
    if HOME="$tmp/home" sh libexec/cs-chalk-session "$(pwd)" enable ""; then exit 1; fi
    [ ! -e "$tmp/home/.xsession" ]
    mkdir "$tmp/home/.netbsd-cs-chalk"
    printf 'build.invalid\n' > "$tmp/home/.netbsd-cs-chalk/selected"
    HOME="$tmp/home" sh libexec/cs-chalk-session "$(pwd)" disable ""
    [ ! -e "$tmp/home/.netbsd-cs-chalk/selected" ]
fi
