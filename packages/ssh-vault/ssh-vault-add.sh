#!/usr/bin/env bash

key_path=""
key_name=""
force=false
gen_new=false
del_local=false

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  echo "Usage: ssh-vault-add [OPTIONS] [KEY_PATH_OR_NAME] [KEY_NAME]"
  echo
  echo "Save an SSH private/public key pair into Bitwarden / Vaultwarden."
  echo
  echo "Options:"
  echo "  -f, --force        Overwrite item in vault if it already exists"
  echo "  -g, --generate     Generate a new Ed25519 key if the specified file does not exist"
  echo "  -d, --delete-local Remove unencrypted private key from disk after successful upload"
  echo "  -h, --help         Show this help message"
  exit 0
fi

while [[ $# -gt 0 ]]; do
  case "$1" in
    -f|--force) force=true; shift ;;
    -g|--generate) gen_new=true; shift ;;
    -d|--delete-local) del_local=true; shift ;;
    -*) echo "[!] Unknown option: $1"; exit 1 ;;
    *)
      if [[ -z "$key_path" ]]; then
        key_path="$1"
      elif [[ -z "$key_name" ]]; then
        key_name="$1"
      fi
      shift
      ;;
  esac
done

if [[ -z "$key_path" ]]; then
  if [[ -f "$HOME/.ssh/id_ed25519" ]]; then
    key_path="$HOME/.ssh/id_ed25519"
    key_name="id_ed25519"
  elif [[ -f "$HOME/.ssh/id_rsa" ]]; then
    key_path="$HOME/.ssh/id_rsa"
    key_name="id_rsa"
  else
    key_path="$HOME/.ssh/id_ed25519"
    key_name="id_ed25519"
  fi
else
  key_path="${key_path/#\~/$HOME}"
  if [[ ! -f "$key_path" && -f "$HOME/.ssh/$key_path" ]]; then
    [[ -z "$key_name" ]] && key_name="$key_path"
    key_path="$HOME/.ssh/$key_path"
  fi
  [[ -z "$key_name" ]] && key_name="$(basename "$key_path")"
fi

if [[ ! -f "$key_path" ]]; then
  if [[ "$gen_new" == true ]]; then
    echo "[*] Generating new Ed25519 key at '$key_path'..."
    mkdir -p "$(dirname "$key_path")"
    ssh-keygen -t ed25519 -f "$key_path" -C "$key_name" || exit 1
  else
    echo -n "[?] Key '$key_path' not found. Generate a new Ed25519 key? [y/N]: "
    read -r answer
    if [[ "$answer" =~ ^[Yy]$ ]]; then
      mkdir -p "$(dirname "$key_path")"
      ssh-keygen -t ed25519 -f "$key_path" -C "$key_name" || exit 1
    else
      echo "[!] Aborted: key file not found."
      exit 1
    fi
  fi
fi

if ! grep -q "PRIVATE KEY" "$key_path" 2>/dev/null; then
  echo "[!] Error: '$key_path' does not appear to be a valid private key."
  exit 1
fi

if [[ -f "${key_path}.pub" ]]; then
  pub_key="$(cat "${key_path}.pub")"
else
  pub_key="$(ssh-keygen -y -f "$key_path" 2>/dev/null || true)"
fi

saved=false
if command -v bw >/dev/null 2>&1; then
  bw_status="$(bw status 2>/dev/null | jq -r '.status // empty' 2>/dev/null || true)"
  if [[ "$bw_status" == "locked" ]]; then
    echo "[*] Vault is locked. Enter master password to unlock:"
    session="$(bw unlock --raw)" || true
    if [[ -n "$session" ]]; then
      export BW_SESSION="$session"
      bw_status="unlocked"
    fi
  fi

  bw_session_args=()
  if [[ -n "${BW_SESSION:-}" ]]; then
    bw_session_args=(--session "$BW_SESSION")
  fi

  if [[ "$bw_status" == "unlocked" ]]; then
    existing_id="$(bw list items --search "$key_name" "${bw_session_args[@]}" 2>/dev/null | jq -r --arg n "$key_name" '.[] | select(.name==$n) | .id' 2>/dev/null | head -n1 || true)"
    if [[ -n "$existing_id" && "$existing_id" != "null" && "$force" != true ]]; then
      echo -n "[?] Item '$key_name' already exists in vault (ID: $existing_id). Overwrite? [y/N]: "
      read -r ans
      [[ "$ans" =~ ^[Yy]$ ]] || exit 1
    fi

    item_json="$(jq -n \
      --arg name "$key_name" \
      --rawfile priv "$key_path" \
      --arg pub "$pub_key" \
      '{
        type: 2,
        name: $name,
        notes: $priv,
        fields: [
          { name: "private-key", value: $priv, type: 1 },
          { name: "public-key", value: $pub, type: 0 }
        ],
        secureNote: { type: 0 }
      }')"

    if [[ -n "$existing_id" && "$existing_id" != "null" ]]; then
      if printf '%s' "$item_json" | jq --arg id "$existing_id" '.id = $id' | bw encode | bw edit item "$existing_id" "${bw_session_args[@]}" >/dev/null; then
        saved=true
      fi
    else
      if printf '%s' "$item_json" | bw encode | bw create item "${bw_session_args[@]}" >/dev/null; then
        saved=true
      fi
    fi
    if [[ "$saved" == true ]]; then
      bw sync >/dev/null 2>&1 || true
    fi
  fi
fi

if [[ "$saved" != true ]] && command -v rbw >/dev/null 2>&1; then
  if ! rbw unlocked >/dev/null 2>&1; then
    rbw unlock || true
  fi
  if rbw unlocked >/dev/null 2>&1; then
    existing_rbw="$(rbw list 2>/dev/null | grep -Fx -- "$key_name" || true)"
    if [[ -n "$existing_rbw" && "$force" != true ]]; then
      echo -n "[?] Item '$key_name' already exists in rbw. Overwrite? [y/N]: "
      read -r ans
      [[ "$ans" =~ ^[Yy]$ ]] || exit 1
      rbw remove "$key_name" 2>/dev/null || true
    fi
    tmp_editor="$(mktemp)"
    trap 'rm -f "$tmp_editor"' EXIT
    chmod 700 "$tmp_editor"
    cat > "$tmp_editor" <<'EOF'
#!/usr/bin/env bash
{
  printf "\n"
  cat "$SSH_VAULT_KEY_PATH"
  printf "\n"
} > "$1"
EOF
    if SSH_VAULT_KEY_PATH="$key_path" EDITOR="$tmp_editor" rbw add "$key_name" >/dev/null 2>&1; then
      saved=true
    fi
    rm -f "$tmp_editor"
    trap - EXIT
    if [[ "$saved" == true ]]; then
      rbw sync >/dev/null 2>&1 || true
    fi
  fi
fi

if [[ "$saved" == true ]]; then
  echo "[+] SSH key '$key_name' saved to Bitwarden / Vaultwarden!"
  [[ -n "$pub_key" ]] && echo "    Public key: $pub_key"
  if [[ "$del_local" == true ]]; then
    rm -f "$key_path"
    echo "[*] Local private key '$key_path' removed."
  fi
else
  echo "[!] Could not save key to Bitwarden. Please ensure 'bw' or 'rbw' is logged in."
  exit 1
fi
