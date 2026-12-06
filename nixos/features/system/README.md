# System and hardware modules (`nixos/features/system/`)

This directory holds display session, VPN, and laptop/GPU hardware modules exposed as `flake.nixosModules.<name>`. Headless base OS settings live in `nixos/features/core/`.

## Modules

### `mangowm.nix` (`flake.nixosModules.mangowm`)

- Display manager: SDDM running on Wayland with KWin (`wayland.enable = true`, `wayland.compositor = "kwin"`) and `sddm-astronaut-theme` (no Xorg server).
- Session: `myMango` Wayland compositor (`programs.mango`), `rofi`, and `xdg.portal.wlr` screencast support with `slurp`.

### `niri.nix` (`flake.nixosModules.niri`)

- Scrollable-tiling Wayland compositor fallback (`myNiri`) with SDDM and `noctalia`.

### `noctalia.nix` (`flake.nixosModules.noctalia`)

- Installs `myNoctalia`, `gtk3`, `xdg-utils`, `wl-clipboard`, `cliphist`, and `pwvucontrol`.
- Enables D-Bus, UPower, and `power-profiles-daemon`.

### `wireguard.nix` (`flake.nixosModules.wireguard`, alias `vpn`)

- Installs `wireguard-tools`, `openfortivpn`, `openconnect`, `networkmanagerapplet`, and `zenity`.
- Enables NetworkManager OpenConnect and OpenVPN plugins, sets `networking.firewall.checkReversePath = "loose"`, adds a passwordless sudo rule for `openfortivpn`, and writes `/etc/openfortivpn/config.example`.

### `laptop.nix` (`flake.nixosModules.laptopFeatures`)

- Hardware firmware (`enableRedistributableFirmware`) and AMD CPU microcode updates.
- BlueZ (`hardware.bluetooth`), `blueman`, and `mt7921e` PCIe ASPM disabled (`disable_aspm=1`).
- Fingerprint daemon (`fprintd`), Logitech wireless (`solaar`), Btrfs/NTFS filesystem support, logind lid-switch `suspend-then-hibernate` (`HandleLidSwitchDocked = "ignore"`), `SYSTEMD_SLEEP_FREEZE_USER_SESSIONS = "false"` on sleep units, and a custom wrapper for both `systemd-suspend` and `systemd-suspend-then-hibernate` with a 1h RTC wake delay and 10s S3→S4 settling window.
- Installs `acpi`.

### `nvidia.nix` (`flake.nixosModules.nvidia`)

- Proprietary open kernel drivers (`hardware.nvidia.open = true`) with PRIME offload (`PCI:5:0:0` AMD iGPU and `PCI:1:0:0` Nvidia dGPU).
- Sets `custom.enableCuda = true` so `ollama`, `blender`, and `wivrn` enable CUDA support on this host.
- Installs `mesa-demos` (`glxinfo`) and `nvidia-vaapi-driver` (`libva-utils`), providing `nvidia-offload`.

### `secure-boot.nix` (`flake.nixosModules.secureBoot`)
- Replaces `systemd-boot` with Lanzaboote-signed UKIs (`pkiBundle = "/var/lib/sbctl"`, `configurationLimit = 5`) and installs `sbctl`.
