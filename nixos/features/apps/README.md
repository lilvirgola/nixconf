# Application modules (`nixos/features/apps/`)

Application suites exposed as `flake.nixosModules.<name>`.

## Modules

### `desktop.nix` (`flake.nixosModules.desktopApps`)
- Browsers and communication: `firefox`, `librewolf`, `vesktop`, `telegram-desktop`, `obsidian`.
- Media and graphics: `mpv`, `vlc`, `spotify`, `pavucontrol`, `picard`, `obs-studio`, `yt-dlp`, `gimp`, `inkscape`, `imv`, and `blender` (wrapped with CUDA and Nvidia offload env vars when `custom.enableCuda` is true).
- Files and documents: `thunar` (with archive and volume plugins), `gvfs`, `tumbler`, `yazi`, `zathura`, `poppler-utils`, `ffmpegthumbnailer`, `grim`, `slurp`, `swappy`, `gnome-calendar`, `libreoffice`, `qalculate-gtk`, `qbittorrent`, plus `adw-gtk3` and `papirus-icon-theme`.

### `dev.nix` (`flake.nixosModules.dev`)
- Core daily tooling: `antigravity` (`programs.antigravity.enable = true`), `docker` (with `docker-compose` and `distrobox`), `uv`, `python3` (with `dbus-python`, `pygobject3`, `cryptography`, `pyopenssl`), `vscode`, `gcc`, `gnumake`, `cmake`, `pkg-config`, `act`, and PlatformIO udev rules.
- Language-specific toolchains (Rust, Go, LaTeX, Embedded, SDR, Godot, Java, C#, Haskell, CTF) live in `templates/` and load per project via `ninit` and `direnv`.

### `antigravity.nix` (`flake.nixosModules.antigravity`)
- Packages `antigravity-ide`, `antigravity-cli`, and `agy` via an overlay and `perSystem.packages`.
- Runs natively on the host with `nix-ld` and `envfs` by default (`useFHS = false`) so `sudo` works in the integrated terminal.

### `security.nix` (`flake.nixosModules.security`)
- Reversing and binary exploitation: `ghidra`, `ghidra-auto`, `gdb` + `pwndbg`, `pwninit`, `pwninit-ghidra`, `pwntools`, `ropper`, `ropgadget`, `one_gadget`, `seccomp-tools`, `rizin`, `radare2`, `imhex`, `jadx`, `ht`, `checksec`, `patchelf`, `elfutils`, `bpftrace`, `strace`, `ltrace`.
- Network, web, and forensics: `wireshark` (adds user to `wireshark` group), `tshark`, `termshark`, `nmap`, `netcat-gnu`, `burpsuite`, `postman`, `gobuster`, `ngrok`, `tunnelmole`, `binwalk`, `stegsolve`, `zsteg`, `john`.
- Cryptography: `sage`, `pycryptodome`, `mtp`.

### `gaming.nix` (`flake.nixosModules.gaming`)
- Imports `nix-gaming.nixosModules.platformOptimizations`.
- Enables Steam (`gamescopeSession`, `proton-ge-bin`, Remote Play and dedicated server firewall ports) and `gamemode`.
- Installs `heroic`, `lutris`, `chiaki-ng`, `prismlauncher`, `mangohud`, `protontricks`, `winetricks`, and `wineWow64Packages.waylandFull`.

### `emulation.nix` (`flake.nixosModules.emulation`)
- Standalone emulators: `pcsx2` (PS2) and `melonds` (Nintendo DS).
- RetroArch (`retroarch.withCores`) preconfigured with classic cores: `mgba`, `snes9x`, `swanstation`, `mesen`, `genesis-plus-gx`, and `mupen64plus`.
- ROM utilities: `mame-tools` (`chdman` for lossless PS2/PS1 ISO to `.chd` compression).

### `eac.nix` (`flake.nixosModules.eac`)
- Integrates `samos667/eacnix` in `specialisation` mode (`addToBootOrder = true`, `generations = 3`), automatically selecting `bazzite` + signed `nvidia-open` on NVIDIA hosts or `fedora` otherwise.
- Enables `services.flatpak.enable` so `org.freedesktop.portal.Flatpak` provides the host-escape path required by EAC Linux v2 inside Steam Runtime (`pressure-vessel` / `umu-run`) containers.
- Adds `"sysctl.kernel.kexec_load_disabled=1"` to `specialisation.eac` kernel parameters plus `systemd.tmpfiles.rules` for `/usr/lib/systemd/system` and `/usr/local/bin`, alongside `eac-reboot`, `eacnix-check`, and `eac-toggle-reboot` (passwordless Daily ↔ EAC reboot action for Noctalia's session menu).

### `vr.nix` (`flake.nixosModules.vr`)
- Imports `android` so `adb` is available for wired Quest 3 tethering and sideloading.
- Enables `services.wivrn` for Meta Quest 3 PCVR streaming (`autoStart = false`, `openFirewall = true`, `highPriority = true`, `steam.importOXRRuntimes = true`). Start the server on demand with `wivrn-dashboard`.
- Enables CUDA encoding (`cudaSupport = true`) and Nvidia PRIME offload env vars in `monadoEnvironment` when `custom.enableCuda` is true.
- Ensures Avahi mDNS firewall port is open, installs `wayvr` (virtual Linux desktop inside VR, selectable as the startup app in `wivrn-dashboard`) and `xrizer`, and writes `~/.config/openvr/openvrpaths.vrpath` pointing to `${pkgs.xrizer}/lib/xrizer`.

### `android.nix` (`flake.nixosModules.android`)
- Device connection and file transfer: `android-tools` (`adb`, `fastboot`), `scrcpy`, `android-file-transfer`, and `gnirehtet` (USB reverse tethering).
- APK inspection and instrumentation: `apktool`, `apksigner`, and `frida-tools`.
- Device maintenance and firmware: `universal-android-debloater`, `payload-dumper-go`, and `heimdall`.
