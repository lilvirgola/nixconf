# Feature modules (`nixos/features/`)

Modules under `nixos/features/` are auto-discovered by `flake.nix` and exposed as `flake.nixosModules.<name>`.

## Subdirectories

- `core/`: `base.nix` (`core`, lean headless-safe OS), `workstation-cli.nix` (`workstationCli`, `nh`, `nix-ld`, `envfs`, personal CLI tools), `desktop.nix` (`desktop`, audio/rtkit/fonts/NetworkManager/Polkit/terminals), `hardening.nix` (`hardening`, headless-safe `auditd`/`fail2ban`/`sops-nix`), `opensnitch.nix` (`opensnitch`, interactive desktop outbound firewall), `home-manager.nix` (`homeManagerCore`, `homeManagerDesktop`).
- `system/`: `display-manager.nix` (`displayManager`, shared Wayland SDDM/KWin), `mangowm.nix`, `niri.nix`, `noctalia.nix`, `laptop.nix` (`laptopFeatures`, hardware-agnostic laptop power/BT), `nvidia.nix`, `secure-boot.nix`, `wireguard.nix` (also aliased as `vpn`).
- `services/`: `tailscale.nix`, `mullvad.nix`, `ollama.nix`, `docker.nix`, `podman.nix`, `virtualisation.nix`, `printing.nix`, `gaming-hardware.nix` (`gamingHardware`).
- `apps/`: `desktop.nix` (`desktopApps`), `dev.nix` (`dev`), `security.nix` (`security`), `gaming.nix` (`gaming`), `emulation.nix` (`emulation`), `eac.nix` (`eac`), `vr.nix` (`vr`), `android.nix` (`android`), `antigravity.nix` (`antigravity`).

## Conventions

- Keep features independent of specific host hardware so they work across VMs, laptops, desktops, and servers. Put board-specific quirks (such as `_acer-a715-42g.nix`) inside `nixos/hosts/<host>/`.
- Use `lib.mkDefault` for settings that a host may want to override (such as `services.openssh.enable`).
- Gate GPU/CUDA behavior on `config.custom.enableCuda` rather than assuming Nvidia hardware is present.
- Add required user groups (`docker`, `libvirtd`, `wireshark`, `gamemode`) inside the feature module that enables the service, not in `core`.
