#!/usr/bin/env bash
# Thin ISO/local shim that delegates to the modular `packages/bootstrap` CLI.
set -euo pipefail

if command -v bootstrap >/dev/null 2>&1; then
  exec bootstrap "$@"
fi

if ! command -v nix >/dev/null 2>&1; then
  echo "Error: 'nix' is required in PATH to run bootstrap." >&2
  exit 1
fi

FLAKE_REF=""
for candidate in "." "$HOME/nixconf" "/etc/nixos" "/mnt/etc/nixos"; do
  if [ -f "$candidate/flake.nix" ] && [ -d "$candidate/nixos" ]; then
    FLAKE_REF="$candidate"
    break
  fi
done

if [ -z "$FLAKE_REF" ]; then
  FLAKE_REF="github:lilvirgola/nixconf"
fi

exec nix --extra-experimental-features "nix-command flakes" run "${FLAKE_REF}#bootstrap" -- "$@"
