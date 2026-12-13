#!/usr/bin/env bash

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  echo "Usage: ssh-vault-load [KEY_NAME]"
  echo
  echo "Load an SSH private key from Bitwarden / Vaultwarden into ssh-agent."
  echo
  echo "Arguments:"
  echo "  KEY_NAME    Name of the vault item (default: id_ed25519)"
  echo
  echo "Options:"
  echo "  -l, --list  List all items in the vault"
  echo "  -h, --help  Show this help message"
  exit 0
fi

if [[ "${1:-}" == "-l" || "${1:-}" == "--list" ]]; then
  exec ssh-vault-list
fi

key_name="${1:-id_ed25519}"
key_data=""

if command -v rbw >/dev/null 2>&1; then
  if ! rbw unlocked >/dev/null 2>&1; then
    echo "[*] Unlocking Bitwarden vault..."
    rbw unlock || exit 1
  fi
  key_data=$(rbw get --field private-key "$key_name" 2>/dev/null || true)
  if [[ -z "$key_data" ]]; then
    key_data=$(rbw get --field ssh-key "$key_name" 2>/dev/null || true)
  fi
  if [[ -z "$key_data" ]]; then
    key_data=$(rbw notes "$key_name" 2>/dev/null || true)
  fi
fi

if [[ -z "$key_data" ]] && command -v bw >/dev/null 2>&1; then
  key_data=$(bw get item "$key_name" 2>/dev/null | jq -r '.sshKey.privateKey // .fields[]? | select(.name=="private-key" or .name=="ssh-key").value // .notes' 2>/dev/null || true)
fi

if [[ -z "$key_data" ]]; then
  echo "[!] Could not find private key for '$key_name' in Bitwarden vault."
  echo "    Make sure the key is in field 'private-key', 'ssh-key', Notes, or an official SSH Key item."
  exit 1
fi

printf '%s\n' "$key_data" | ssh-add -t 3600 -
echo "[+] SSH key '$key_name' loaded into ssh-agent (1h TTL)!"
ssh-add -l
