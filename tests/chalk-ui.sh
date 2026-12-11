#!/bin/sh
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sh config/chalk/build-ui.sh "$tmp/ui"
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

# The Ledger profile registers completion independently of the optional package.
HOME="$tmp/ledger-home" bash --noprofile --norc -c '
    source config/chalk/ledger.bashrc
    csupdate() { printf "%s\n" "insertion C sort" "invariant SMT"; }
    complete -p csupdate | grep -q _ledger_complete_csupdate
    COMP_WORDS=(csupdate ch); COMP_CWORD=1; _ledger_complete_csupdate
    [[ ${COMPREPLY[*]} == "check chalk" ]] || exit 1
    COMP_WORDS=(csupdate chalk bu); COMP_CWORD=2; _ledger_complete_csupdate
    [[ ${COMPREPLY[*]} == build ]] || exit 1
    COMP_WORDS=(csupdate lab insertion inv); COMP_CWORD=3; _ledger_complete_csupdate
    [[ ${COMPREPLY[*]} == invariant ]]
'

if [ "$(id -u)" -ne 0 ]; then
    mkdir "$tmp/viewer"
    cat > "$tmp/viewer/viewnior" <<'STUB'
#!/bin/sh
[ "$#" -eq 2 ] && [ "$1" = -- ] && [ "$2" = 'photo with spaces.png' ]
STUB
    chmod +x "$tmp/viewer/viewnior"
    PATH="$tmp/viewer:$PATH" sh libexec/cs-app "$PWD" images 'photo with spaces.png'
fi
