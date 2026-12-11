# Ledger interactive Bash profile. Does not modify the user's login shell.
if [[ -r ~/.bashrc ]]; then source ~/.bashrc; fi
export HISTSIZE=10000 HISTFILESIZE=20000 HISTCONTROL=ignoreboth
_history_dir="$HOME/.netbsd-cs-ledger"
if [[ ! -L "$_history_dir" ]] && (umask 077; mkdir -p "$_history_dir") && [[ -O "$_history_dir" ]]; then
    chmod 700 "$_history_dir"
    if [[ ! -L "$_history_dir/history" ]] && (umask 077; touch "$_history_dir/history") && [[ -f "$_history_dir/history" && -O "$_history_dir/history" ]]; then
        chmod 600 "$_history_dir/history"
        export HISTFILE="$_history_dir/history"
    else
        unset HISTFILE
    fi
else
    unset HISTFILE
fi
shopt -s histappend
set -o emacs
if [[ -n "${HISTFILE:-}" ]]; then
    _ledger_sync_history() { history -a; history -n; }
    # Preserve scalar and array forms of an existing Bash prompt hook.
    case "$(declare -p PROMPT_COMMAND 2>/dev/null)" in
        'declare -a '*) PROMPT_COMMAND+=("_ledger_sync_history");;
        *) PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND; }_ledger_sync_history";;
    esac
fi
# Load pkgsrc's command-specific completions once if they are installed.
if [[ $- == *i* && ! ${BASH_COMPLETION_VERSINFO+x} &&
      -r /usr/pkg/share/bash-completion/bash_completion ]]; then
    source /usr/pkg/share/bash-completion/bash_completion
fi

_ledger_complete_csupdate() {
    local current="${COMP_WORDS[COMP_CWORD]}" choices=""
    COMPREPLY=()
    if (( COMP_CWORD == 1 )); then
        choices='help status check upgrade packages audit system rollback doctor init resources desktop controls graphics panel chalk launch lab browser terminal network'
    elif (( COMP_CWORD == 2 )); then
        case "${COMP_WORDS[1]}" in
            desktop) choices='apply restore menu install';;
            controls) choices='apply safe restore';;
            chalk) choices='ui appearance source build enable disable status help';;
            browser) choices='dillo lynx firefox';;
            network) choices='install status help';;
            upgrade) choices='--signed';;
            launch) choices='terminal files images launcher settings emacs python lisp scheme ocaml maxima octave pari reading-room handbook labs experiment workspace manual firefox dillo lynx network doctor';;
        esac
    fi
    if (( COMP_CWORD >= 2 )) && [[ ${COMP_WORDS[1]} == lab ]]; then
        choices=$(csupdate lab --list 2>/dev/null | awk '{print $1}')
        if (( COMP_CWORD == 2 )); then choices+=" --list --help"; fi
    fi
    [[ -n $choices ]] || return 0
    mapfile -t COMPREPLY < <(compgen -W "$choices" -- "$current")
}
if ! complete -p csupdate >/dev/null 2>&1; then
    complete -o bashdefault -o default -F _ledger_complete_csupdate csupdate
fi
PS1='\[\e[38;5;117m\]\u@\h\[\e[0m\]:\[\e[38;5;153m\]\w\[\e[0m\] \$ '
