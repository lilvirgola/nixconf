export PATH="$HOME/.local/bin:$HOME/go/bin:$PATH"
export GPG_TTY=$(tty)
export DOCKER_HOST="unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/podman/podman.sock"
export PODMAN_COMPOSE_WARNING_LOGS=false

if [[ -z "$SSH_AUTH_SOCK" ]]; then
  user_runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  if [[ -S "$user_runtime/ssh-agent" ]]; then
    export SSH_AUTH_SOCK="$user_runtime/ssh-agent"
  fi
fi

unalias open 2>/dev/null
open() {
  for f in "$@"; do
    xdg-open "$f" >/dev/null 2>&1 &
  done
}
