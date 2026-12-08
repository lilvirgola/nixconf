# Bitwarden CLI (bw) wrapper: exports/unsets BW_SESSION in the current shell
bw() {
  case "${1:-}" in
    unlock)
      shift
      if [[ " $* " =~ " --check " || " $* " =~ " -h " || " $* " =~ " --help " ]]; then
        command bw unlock "$@"
        return $?
      fi
      local session
      session=$(command bw unlock --raw "$@")
      local exit_code=$?
      if [[ $exit_code -eq 0 && -n "$session" ]]; then
        export BW_SESSION="$session"
        if [[ " $* " =~ " --raw " ]]; then
          echo "$session"
        else
          echo "[✓] Vault unlocked and BW_SESSION exported into current shell." >&2
        fi
      else
        return $exit_code
      fi
      ;;
    login)
      shift
      if [[ " $* " =~ " --check " || " $* " =~ " -h " || " $* " =~ " --help " ]]; then
        command bw login "$@"
        return $?
      fi
      local session
      session=$(command bw login --raw "$@")
      local exit_code=$?
      if [[ $exit_code -eq 0 && -n "$session" ]]; then
        export BW_SESSION="$session"
        if [[ " $* " =~ " --raw " ]]; then
          echo "$session"
        else
          echo "[✓] Logged in and BW_SESSION exported into current shell." >&2
        fi
      else
        return $exit_code
      fi
      ;;
    lock)
      command bw lock "$@"
      local exit_code=$?
      unset BW_SESSION
      echo "[*] Vault locked and BW_SESSION cleared."
      return $exit_code
      ;;
    logout)
      command bw logout "$@"
      local exit_code=$?
      unset BW_SESSION
      echo "[*] Logged out and BW_SESSION cleared."
      return $exit_code
      ;;
    *)
      if [[ -t 0 && -z "${BW_SESSION:-}" && -n "${1:-}" && "$1" != "status" && "$1" != "config" && "$1" != "help" && "$1" != "--help" && "$1" != "-h" && "$1" != "--version" && "$1" != "-v" ]]; then
        local st
        st=$(command bw status 2>/dev/null | jq -r '.status // empty' 2>/dev/null || true)
        if [[ "$st" == "locked" ]]; then
          echo "[*] Bitwarden vault is locked. Unlocking..."
          local session
          session=$(command bw unlock --raw)
          if [[ -n "$session" ]]; then
            export BW_SESSION="$session"
            echo "[✓] Vault unlocked and BW_SESSION exported."
          else
            return 1
          fi
        fi
      fi
      command bw "$@"
      ;;
  esac
}
