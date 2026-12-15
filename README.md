# nixconf

NixOS and Home Manager flake for physical workstations, VMs, headless servers, a Raspberry Pi 4, and a custom rescue ISO.

See [ARCHITECTURE.md](./ARCHITECTURE.md) for where modules belong and how to extend or refactor the configuration. See [INSTALL.md](./INSTALL.md) for fresh installations, Secure Boot setup, and recovery.

## Hosts

| Host | Arch | Role | Disk and boot |
| :--- | :--- | :--- | :--- |
| `laptop` | `x86_64-linux` | Acer Aspire 7 A715-42G, AMD and Nvidia PRIME, MangoWM, gaming, security | Lanzaboote Secure Boot, `eacnix`, LUKS Btrfs and swap |
| `desktop` | `x86_64-linux` | Workstation without laptop or Nvidia quirks, MangoWM | `systemd-boot`, `disko` Btrfs |
| `vm` | `x86_64-linux` | Graphical QEMU/KVM VM with MangoWM, SPICE, and VS Code Server | GRUB, `qemu-guest` |
| `vm-minimal` | `x86_64-linux` | Headless CLI-only VM for fast evaluation and testing | GRUB and EFI, `disko` ext4 |
| `server` | `x86_64-linux` | Headless homelab server with rootless Podman, Tailscale, `hardening`, and key-only SSH | `systemd-boot`, `disko` Btrfs |
| `raspberrypi` | `aarch64-linux` | Raspberry Pi 4 headless server with rootless Podman, Tailscale, `hardening`, and key-only SSH | `sd-image-aarch64` (`nix build .#packages.aarch64-linux.raspberrypi-sd`) |
| `iso` | `x86_64-linux` | Rescue and install USB image with `disko`, `bootstrap`, and disk tools | Bootable ISO (`nix build .#iso`) |

Run `bootstrap list` (or `nix run .#bootstrap -- list`) to inspect host metadata directly from `nixos/hosts/*/host.json`.

## What goes where

| Path | Put here | Auto-imported by `flake.nix` |
| :--- | :--- | :--- |
| `nixos/settings.nix` | User identity, SSH keys, locale, theme, default apps, `enableCuda`, `enableCoredumps` | Yes |
| `nixos/features/core/` | Base OS (`core`), workstation CLI and `nh` (`workstationCli`), graphical base (`desktop`), headless hardening (`hardening`), desktop firewall (`opensnitch`), Home Manager wiring | Yes |
| `nixos/features/system/` | Display manager (`displayManager`), compositors (`mangowm`, `niri`), shell (`noctalia`), generic laptop, GPU, Secure Boot, and VPN modules | Yes |
| `nixos/features/services/` | Opt-in daemons (`podman`, `docker`, `tailscale`, `mullvad`, `ollama`, `virtualisation`, `printing`, `gamingHardware`) | Yes |
| `nixos/features/apps/` | Opt-in software suites (`desktopApps`, `dev`, `security`, `gaming`, `emulation`, `eac`, `vr`, `android`, `antigravity`) | Yes |
| `nixos/hosts/<name>/` | Host composition, hardware scan, `_disko.nix`, board-specific `_*.nix` quirks, `host.json` | `default.nix` and `configuration.nix` only (`_*` skipped) |
| `home/` | Home Manager dotfiles (`core.nix`, `desktop.nix`, `vr.nix`) reading `osConfig.custom.*` | No (imported by NixOS modules) |
| `wrappedPrograms/` | Standalone wrapped binaries (`myMango`, `myNiri`, `myNoctalia`, `myKitty`) plus `_keybindings.nix` and `_helpers.nix` | Yes (`_*` skipped) |
| `packages/` | Custom packages (`bootstrap`, `deploy`, `display-switch`, `force-kill`, `keyhints`, `kssh`, `mtp`, `nbox`, `ninit`, `pinggy`, `playit`, `ssh-vault`, `tunnelmole`) | Yes (`_*` skipped) |
| `templates/` | Per-project devShell templates used by `ninit` and `nix flake init` | No (exported via `lib/templates.nix`) |
| `lib/` | `flake-parts` systems (`parts.nix`), formatter and checks (`fmt.nix`), template map (`templates.nix`) | Yes |
| `assets/` | Static configs and helper scripts referenced by Nix modules (Kitty SSH configs, fastfetch config, ASCII cats, pwn helpers) | No |

## Daily commands

```bash
# Rebuild the current workstation (uses nh with ~/nixconf and $(hostname))
nh os switch          # aliases: rebuild, nrs
nh os test            # alias: nrt
nh os boot            # alias: nrb
nh os switch --update # alias: nru
sudo nixos-rebuild switch --flake .#laptop  # fallback before nh is installed

# Format and run flake checks
nix fmt .
nix flake check
nix develop           # also points git core.hooksPath to .githooks

# Host discovery, scaffolding, and remote deployment
bootstrap list
bootstrap new-host <name>
deploy server
deploy raspberrypi virgola@raspberrypi --remote-build

# Project devShells, containers, and VM/image builds
ninit                 # interactive project template picker
nbox --help           # OCI containers, ephemeral KVM VMs, sandboxes, flake doctor
nix build .#vm
nix run .#vm-minimal
nix build .#iso
nix build .#packages.aarch64-linux.raspberrypi-sd
```

## Keybindings

Press `SUPER + H` (`keyhints`) for the searchable Rofi shortcut menu or `keyhints --table` for the full list. The definitions in `wrappedPrograms/_keybindings.nix` and `wrappedPrograms/niri.nix` are the source of truth.

| Shortcut | Action |
| :--- | :--- |
| `SUPER + Return` | Open Kitty terminal |
| `SUPER + D` / `SUPER + S` | Toggle Noctalia app launcher |
| `SUPER + Q` | Close focused window |
| `SUPER + Shift + Q` | Force kill focused window and its full process or game supervisor tree (`SIGKILL`) |
| `SUPER + Ctrl + Q` | Open Rofi force-kill picker (pins zombie parents and running games at the top) |
| `SUPER + P` | Open display mode switcher (`display-switch`) |
| `SUPER + Shift + S` | Area screenshot with Swappy annotation |
| `Ctrl + Alt + L` | Lock screen |
| `Ctrl + Alt + P` | Open Noctalia session and power menu |
