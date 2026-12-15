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
  local -a _all_hosts=()
  local line host field first
  local -a parts

  if [[ -r "$HOME/.ssh/config" ]]; then
    while IFS= read -r line; do
      if [[ "$line" == [Hh][Oo][Ss][Tt][[:space:]]* ]]; then
        parts=(${=line})
        for host in "${(@)parts[2,-1]}"; do
          [[ "$host" == *[*?]* ]] && continue
          _all_hosts+=("$host")
        done
      fi
    done < "$HOME/.ssh/config"
  fi

  if [[ -r "$HOME/.ssh/known_hosts" ]]; then
    while IFS= read -r line; do
      [[ -z "$line" || "$line" == \|* || "$line" == \#* ]] && continue
      first="${line%% *}"
      for field in ${(s:,:)first}; do
        field="${field#\[}"
        field="${field%%\]*}"
        [[ -n "$field" ]] && _all_hosts+=("$field")
      done
    done < "$HOME/.ssh/known_hosts"
  fi

  if [[ -r "$HOME/.config/kitty/ssh_hosts.conf" ]]; then
    while IFS= read -r line; do
      line="${line#"${line%%[![:space:]]*}"}"
      if [[ "$line" == hostname[[:space:]]* ]]; then
        parts=(${=line})
        for host in "${(@)parts[2,-1]}"; do
          [[ "$host" == *[*?]* ]] && continue
          _all_hosts+=("$host")
        done
      fi
    done < "$HOME/.config/kitty/ssh_hosts.conf"
  fi

  if (( ${#_all_hosts} )); then
    zstyle ':completion:*:hosts' hosts ${(u)_all_hosts}
  fi
  zstyle ':completion:*:*:(s|ssh|kitten):*' tag-order 'hosts' 'users'
}
_setup_ssh_hosts

zstyle ':fzf-tab:complete:(s|ssh|kitten):*' fzf-preview 'grep -A 8 -i -w "Host $word" ~/.ssh/config 2>/dev/null || grep -B 1 -A 5 -w "$word" ~/.config/kitty/ssh_hosts.conf 2>/dev/null || true'
