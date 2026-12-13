export PATH="$HOME/.local/bin:$HOME/go/bin:$PATH"
[[ -n "${TTY:-}" ]] && export GPG_TTY="$TTY"

user_runtime="${XDG_RUNTIME_DIR:-/run/user/$UID}"

if [[ -S "$user_runtime/podman/podman.sock" ]]; then
  export DOCKER_HOST="unix://$user_runtime/podman/podman.sock"
  export PODMAN_COMPOSE_WARNING_LOGS=false
fi

if [[ -z "${SSH_AUTH_SOCK:-}" && -S "$user_runtime/ssh-agent" ]]; then
  export SSH_AUTH_SOCK="$user_runtime/ssh-agent"
fi

unalias open 2>/dev/null
open() {
  for f in "$@"; do
    xdg-open "$f" >/dev/null 2>&1 &
  done
}
