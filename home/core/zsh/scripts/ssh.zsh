s() {
  kssh "$@"
}
compdef _ssh s=ssh
compdef _ssh kssh=ssh

kitten() {
  if [[ "$1" == "ssh" ]]; then
    shift
    s "$@"
  else
    builtin command kitten "$@"
  fi
}

_kitten() {
  local curcontext="$curcontext"
  if (( CURRENT == 2 )); then
    _values 'kitten subcommand' 'ssh[Connect to SSH host using kitten]'
  elif [[ "${words[2]}" == "ssh" ]]; then
    local service=ssh
    words=("ssh" "${(@)words[3,-1]}")
    CURRENT=$(( CURRENT - 1 ))
    _ssh "$@"
  fi
}
compdef _kitten kitten

_ssh_hosts() {
  _hosts "$@"
}

_setup_ssh_hosts() {
  local -a _all_hosts
  if [[ -r "$HOME/.ssh/config" ]]; then
    _all_hosts+=(${(s: :)$(sed -ne 's/^[Hh][Oo][Ss][Tt][[:space:]]\+//p' "$HOME/.ssh/config" 2>/dev/null | tr '\n' ' ' | sed -e 's/[*?][^ ]*//g')})
  fi
  if [[ -r "$HOME/.ssh/known_hosts" ]]; then
    _all_hosts+=(${(f)"$(grep -v '^[|#]' "$HOME/.ssh/known_hosts" 2>/dev/null | cut -d' ' -f1 | tr ',' '\n' | sed -e 's/\[//g' -e 's/\].*//g' | sort -u)"})
  fi
  if [[ -r "$HOME/.config/kitty/ssh_hosts.conf" ]]; then
    _all_hosts+=(${(s: :)$(sed -ne 's/^[[:space:]]*hostname[[:space:]]\+//p' "$HOME/.config/kitty/ssh_hosts.conf" 2>/dev/null | tr '\n' ' ' | sed -e 's/[*?][^ ]*//g')})
  fi
  if (( ${#_all_hosts} )); then
    zstyle ':completion:*:hosts' hosts ${(u)_all_hosts}
  fi
  zstyle ':completion:*:*:(s|ssh|kitten):*' tag-order 'hosts' 'users'
}
_setup_ssh_hosts

zstyle ':fzf-tab:complete:(s|ssh|kitten):*' fzf-preview 'grep -A 8 -i -w "Host $word" ~/.ssh/config 2>/dev/null || grep -B 1 -A 5 -w "$word" ~/.config/kitty/ssh_hosts.conf 2>/dev/null || true'
