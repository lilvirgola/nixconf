# Architecture and extension guide

This document explains how `nixconf` loads modules, where each kind of configuration belongs, and how to add or refactor parts of the flake without breaking other hosts.

## Module loading and naming rules

`flake.nix` uses `flake-parts` and `importTree` to load every `.nix` file in the repository automatically, except:

1. `flake.nix` itself.
2. Everything inside `templates/` and `home/`.
3. Any file whose filename starts with `_` (such as `_disko.nix`, `_acer-a715-42g.nix`, `_keybindings.nix`, `_helpers.nix`, `_oci.nix`, or `_vm.nix`).

Two consequences follow from this loader:

- New `.nix` files outside `templates/` and `home/` must be valid `flake-parts` modules (wrapping NixOS modules under `flake.nixosModules.<name>` or packages under `perSystem.packages.<name>`). Helper files imported manually with `import ./_helper.nix` must use the `_` prefix so `importTree` skips them.
- Flakes ignore untracked files in Git. After creating any new file, run `git add -N <path>` (or `git add <path>`) before running `nix eval`, `nix build`, or `nix flake check`.

`nixos/settings.nix` defines `options.custom.*` (user identity, authorized SSH keys, locale, timezone, default desktop entries, theme, `enableCuda`, and `enableCoredumps`). NixOS modules read `config.custom.*` and Home Manager modules read `osConfig.custom.*` so host identity stays in one file.

## Layer boundaries

```text
nixos/settings.nix (custom.* identity, locale, theme, toggles)
  ├── nixos/features/core/base.nix        -> flake.nixosModules.core (headless base OS)
  ├── nixos/features/core/hardening.nix   -> flake.nixosModules.hardening (auditd, fail2ban, sops-nix)
  ├── nixos/features/core/opensnitch.nix  -> flake.nixosModules.opensnitch (desktop firewall + UI)
  ├── nixos/features/core/workstation-cli.nix -> flake.nixosModules.workstationCli (nh, nix-ld, envfs, CLI tools)
  └── nixos/features/core/desktop.nix     -> flake.nixosModules.desktop (PipeWire + rtkit, fonts, Polkit, HM desktop, workstationCli)
        ├── nixos/features/system/*       -> displayManager, mangowm, niri, noctalia, laptopFeatures, nvidia, secureBoot, wireguard
        ├── nixos/features/services/*     -> podman, docker, tailscale, mullvad, ollama, virtualisation, printing, gamingHardware
        └── nixos/features/apps/*         -> desktopApps, dev, security, gaming, emulation, eac, vr, android, antigravity
              └── nixos/hosts/<name>/     -> host assembly, hardware scan / _disko.nix, board _*.nix quirks, host.json
```

### Headless vs. graphical boundary

`nixos/features/core/base.nix` (`core`) holds only configuration safe for headless servers, VMs, and the rescue ISO: Nix daemon settings, `zramSwap`, `earlyoom`, BBR networking, hardened `openssh`, `systemd-resolved`, `sudo`, kernel and network sysctls, and minimal diagnostic CLI packages.

Graphical and personal workstation tooling stays out of `core`. `desktop.nix` pulls in `homeManagerDesktop` and `workstationCli` (which provides `programs.nh`, `nix-ld`, `envfs`, and interactive tools such as `rbw`, `bitwarden-cli`, `ninit`, `nbox`, `kssh`, and `ssh-vault`). Likewise, `hardening.nix` contains only headless security controls (`auditd`, `fail2ban` tied to `services.openssh.enable`, and `sops-nix`), while `opensnitch.nix` adds the desktop outbound firewall and tray UI separately.

### Home Manager vs. `wrappedPrograms/`

User dotfiles that programs read from `$HOME` or `$XDG_CONFIG_HOME` belong in `home/`. `home/core/` configures `zsh`, `git`, `direnv`, `fzf`, `zoxide`, and `fastfetch` for all installed hosts (`server` and `raspberrypi` import `homeManagerCore`). `home/desktop/` configures GTK, dconf, pointer cursors, XDG MIME defaults, Zathura, Thunar custom actions, and Kitty SSH assets for graphical hosts. Feature-specific dotfiles such as `home/vr.nix` are imported directly by their matching NixOS module (`vr.nix`).

Standalone desktop applications whose configuration can be baked into the Nix store live in `wrappedPrograms/` using `BirdeeHub/nix-wrapper-modules` (or `symlinkJoin` for `myNoctalia`). Because each wrapper produces an executable with its config inside `/nix/store`, you can run `nix run .#myMango` or `nix run .#myNoctalia` without colliding with files in `~/.config`.

Compositor bindings and helpers stay synchronized across three consumers:

- `wrappedPrograms/_helpers.nix` defines the shared screenshot scripts (`screenshotSwappy`, `screenshotFull`, `screenshotArea`).
- `wrappedPrograms/_keybindings.nix` defines MangoWM `bind` rules and the structured entries read by `packages/keyhints/`.
- `wrappedPrograms/niri.nix` mirrors the bindings for Niri and reuses `_helpers.nix` and `packages/force-kill`.

### Hardware, CUDA, and group isolation

- Keep files under `nixos/features/` free of board-specific workarounds. Hardware quirks for a specific machine (such as Acer Aspire 7 A715-42G sleep settling, `mt7921e` ASPM flags, `fprintd`, and `solaar` in `nixos/hosts/laptop/_acer-a715-42g.nix`) belong in `nixos/hosts/<host>/` as `_`-prefixed NixOS modules.
- Gate GPU acceleration on `config.custom.enableCuda` (set automatically by `nvidia.nix`) so `ollama`, `blender`, and `wivrn` do not pull CUDA dependencies onto non-Nvidia hosts.
- Add supplementary user groups (`wireshark`, `docker`, `libvirtd`, `gamemode`) in the feature module that enables the service rather than in `core`.
- Prefer local `overrideAttrs` inside the owning feature module (as in `antigravity.nix`, `security.nix`, and `gaming.nix`) over global `nixpkgs.overlays`, so `nixpkgs` is evaluated once without polluting unrelated modules.

## Decision table: where to put a change

| What you are adding or changing | Target location |
| :--- | :--- |
| Primary user, SSH key, locale, default app, `enableCoredumps` | `nixos/settings.nix` |
| Kernel sysctl, Nix daemon setting, or headless base package | `nixos/features/core/base.nix` |
| Interactive workstation CLI tool or `nh` setting | `nixos/features/core/workstation-cli.nix` |
| Graphical base service (PipeWire, fonts, Polkit, keyring) | `nixos/features/core/desktop.nix` |
| Desktop application | `nixos/features/apps/desktop.nix` |
| System daemon or container runtime | `nixos/features/services/<name>.nix` |
| Board-specific kernel parameter, modprobe rule, or sleep fix | `nixos/hosts/<host>/_<board>.nix` |
| Host module list, disk layout, or bootloader override | `nixos/hosts/<host>/configuration.nix` and `_disko.nix` |
| Zsh alias, shell function, Git config, MIME type, or GTK theme | `home/core/` or `home/desktop/` |
| MangoWM / Niri / Noctalia / Kitty config or keybinding | `wrappedPrograms/` |
| Custom script or Python CLI tool | `packages/<name>/default.nix` |
| Per-project language toolchain or CTF workspace | `templates/<name>/` and `lib/templates.nix` |
| Static asset copied into store or `$HOME` | `assets/` |

## Extension recipes

### Adding a host

1. Run `bootstrap new-host <name>` (or create `nixos/hosts/<name>/default.nix`, `configuration.nix`, `host.json`, and `_disko.nix` or `hardware.nix`).
2. Import `self.nixosModules.core` plus `homeManagerCore` (headless) or `desktop` (graphical), and `hardening` if appropriate.
3. Track the new directory with `git add -N nixos/hosts/<name>` and evaluate it with `nix eval .#nixosConfigurations.<name>.config.system.build.toplevel.drvPath`.

`flake.nix`, `bootstrap`, and `.github/workflows/check.yml` discover new hosts automatically.

### Adding a feature module

1. Create `nixos/features/<category>/<name>.nix` exporting `flake.nixosModules.<camelCaseName> = { ... }: { ... };`.
2. Use `lib.mkDefault` for options a host might override (such as `services.openssh.enable` or firewall ports).
3. Track the file with `git add -N`, import `self.nixosModules.<camelCaseName>` in the target host's `configuration.nix`, and run `nix eval` on all affected hosts.

### Adding a custom package

1. Create `packages/<name>/default.nix` exporting `perSystem.packages.<name>`.
2. Keep non-module helper `.nix` files prefixed with `_` (as in `packages/nbox/nix/_oci.nix`).
3. Put Python unit tests under `packages/<name>/tests/` (`pytestCheckHook` runs during `nix build`), and use `pkgs.writeShellApplication` for Bash tools so `shellcheck` runs at build time. `lib/fmt.nix` automatically includes all `.py` and `.sh` files under `packages/` in `checks.python-lint` and `checks.shell-lint`.

### Adding or changing a keybinding

1. Edit `wrappedPrograms/_keybindings.nix` (updates both `myMango` and the `keyhints` cheatsheet). If the action should be runnable from the `keyhints` Rofi menu, add its action tag in `packages/keyhints/keyhints.sh`.
2. Mirror the shortcut in `wrappedPrograms/niri.nix`.
3. Reuse `wrappedPrograms/_helpers.nix` or `packages/force-kill` rather than duplicating shell snippets.

### Adding a project template

1. Create `templates/<name>/` with `flake.nix`, `template.json`, and starter files.
2. Register `<name>` in `lib/templates.nix`. Both `ninit` and `.github/workflows/check-templates.yml` discover registered templates automatically.

### Adding a Home Manager module

1. Put modules for all hosts in `home/core/` (imported via `home/core/default.nix`) and graphical-only modules in `home/desktop/`.
2. For aliases or environment variables that depend on optional NixOS features, guard them on `osConfig` (for example `osConfig.services.ollama.enable or false` in `home/core/zsh/aliases.nix`, or `[[ -S ... ]]` in `home/core/zsh/scripts/env.zsh`).

### Managing secrets with `sops-nix`

`nixos/features/core/hardening.nix` imports `sops-nix` and points `sops.age.keyFile` at `/var/lib/sops-nix/key.txt`. Place the host's age private key there before declaring `sops.secrets.*` in host or feature modules.

## Refactoring and validation workflow

Enable the repository Git hooks once by entering `nix develop` (sets `core.hooksPath = .githooks`):

- `.githooks/pre-commit` runs `alejandra --check`, `statix`, `deadnix`, `ruff`, and `shellcheck` on staged files.
- `.githooks/pre-push` runs `nix flake check` on every push, and runs the single-process multi-host `nix eval` when pushing to `main` (or when `PRE_PUSH_FULL=1`).

`lib/fmt.nix` scopes `checks.nix-fmt`, `checks.nix-lint`, `checks.python-lint`, and `checks.shell-lint` with `lib.fileset.toSource`, so editing a workflow or doc file does not invalidate Nix/Python/shell lint caches.

Before committing Nix changes:

```bash
git add -N .
nix fmt .
nix flake check
nix eval --json .#nixosConfigurations \
  --apply 'builtins.mapAttrs (_: h: h.config.system.build.toplevel.drvPath)'
```

GitHub Actions enforces these workflows in `.github/workflows/`:

- `check.yml`: runs `nix flake check`, evaluates every host under `nixosConfigurations`, and builds and tests custom packages on pull requests to `main`.
- `check-templates.yml`: evaluates template devShells in parallel on template pull requests and weekly on Sundays.
- `security.yml`: runs `zizmor` when `.github/**` changes and weekly on Mondays.
- `update-flake-lock.yml`: opens a weekly Monday PR updating `flake.lock`.
- `dependabot-auto-merge.yml`: enables squash auto-merge for Dependabot patch and minor updates whose compatibility score is at least 80%.
- `build-images.yml`: builds `.#iso` and `.#packages.aarch64-linux.raspberrypi-sd` on manual dispatch.
