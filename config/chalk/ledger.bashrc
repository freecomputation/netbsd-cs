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
PS1='\[\e[38;5;117m\]\u@\h\[\e[0m\]:\[\e[38;5;153m\]\w\[\e[0m\] \$ '
