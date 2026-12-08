# Custom packages (`packages/`)

Each package lives in its own directory (`packages/<name>/default.nix`), auto-discovered by `flake.nix` and exposed under `perSystem.packages.<name>`. Helper `.nix` files prefixed with `_` (such as `packages/nbox/nix/_oci.nix`) are skipped by `importTree`.

Build or run any package directly:

```bash
nix run .#ninit
nix run .#nbox -- --help
nix build .#keyhints
```

## Available packages

- `bootstrap` ([packages/bootstrap](./bootstrap/default.nix)): Modular Python CLI (`rich` + `questionary`) for dynamic NixOS host discovery (`bootstrap list`), provisioning/rebuilds (`bootstrap install` with `disko` confirmation and EAC specialisation awareness), and new host scaffolding (`bootstrap new-host`).
- `nbox` ([packages/nbox](./nbox/default.nix)): Flake workspace companion CLI acting on the current directory's `flake.nix` — builds pure-Nix OCI images (`container build|run`), scaffolds multi-stage `Containerfile`/`Dockerfile` (`container init`), boots ephemeral or isolated headless NixOS KVM VMs (`vm run|init`), launches `bwrap`/Podman sandboxes (`sandbox`), generates `compose.yml` stacks (`compose`), runs flake diagnostics (`doctor`), scaffolds hardened CI (`ci`), and exports portable tarballs (`export`).
- `ninit` ([packages/ninit](./ninit/default.nix)): Interactive Python CLI (`rich` + `questionary`) that scaffolds projects from `templates/`, initializes Git, stages files, and runs `direnv allow`.
- `keyhints` ([packages/keyhints](./keyhints/default.nix)): Searchable `rofi` keybinding cheatsheet (`SUPER + H`) with a `yad` table mode (`keyhints --table`).
- `display-switch` ([packages/display-switch](./display-switch/default.nix)): Modular Python N-monitor Wayland display manager (`SUPER + P`) for MangoWM (`wlr-randr`) and Niri (`niri msg`) featuring 2-phase layout commits, cursor-isolated `wl-mirror`, adaptive `rofi` menus, CLI subcommands (`only`, `extend`, `place`, `mirror`, `output`, `profile`, `auto`), and saved profiles (`~/.config/display-switch/profiles.json`).
- `kssh` ([packages/kssh](./kssh/default.nix)): Interactive `kitten ssh` profile manager (`s <host>`) that stores per-host templates in `~/.config/kitty/ssh_hosts.conf`.
- `ssh-vault` ([packages/ssh-vault](./ssh-vault/default.nix)): Provides `ssh-vault-load`, `ssh-vault-add`, and `ssh-vault-list` to store and load SSH keys from Bitwarden/Vaultwarden (`rbw` or `bw`) into `ssh-agent`.
- `mtp` ([packages/mtp](./mtp/default.nix)): Interactive Many-Time Pad XOR cryptanalysis tool (`mtp ciphertexts.txt -o decrypted.json`).
- `tunnelmole` ([packages/tunnelmole](./tunnelmole/default.nix)): Reverse tunnel client (`tmole 8080`).
- `deploy` ([packages/deploy](./deploy/default.nix)): Remote NixOS deployment wrapper around `nixos-rebuild --target-host` (`deploy server`, `deploy raspberrypi`).
