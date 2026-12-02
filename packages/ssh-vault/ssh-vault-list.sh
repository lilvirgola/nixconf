#!/usr/bin/env bash

if command -v rbw >/dev/null 2>&1 && rbw unlocked >/dev/null 2>&1; then
  echo "[*] Items in Bitwarden vault (rbw):"
  rbw list
elif command -v bw >/dev/null 2>&1; then
  echo "[*] Items in Bitwarden vault (bw):"
  bw list items 2>/dev/null | jq -r '.[].name' 2>/dev/null || true
else
  echo "[!] Please unlock rbw ('rbw unlock') or bw ('bw unlock') first."
  exit 1
fi
