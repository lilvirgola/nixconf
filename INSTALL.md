# Installation and recovery guide

This guide covers fresh NixOS installations from `nixconf`, building custom install media, enabling Lanzaboote Secure Boot and `eacnix`, and verifying a new system after first boot.

## Choosing an install method

For new x86_64 machines (`laptop`, `desktop`, `server`, `vm`, `vm-minimal`), the fastest path is booting an installer USB and running `bootstrap.sh --host <host> --disko`. If you want custom partition sizes or want to preserve an existing layout, partition manually and run `bootstrap.sh --host <host>` without `--disko`.

## Building install media

### Custom rescue ISO (`x86_64-linux`)

The `.#iso` target builds a minimal rescue image preloaded with `disko`, `bootstrap`, `btrfs-progs`, `cryptsetup`, and disk recovery tools.

```bash
nix build .#iso
sudo dd if=result/iso/*.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

### Raspberry Pi 4 SD image (`aarch64-linux`)

Build the compressed SD image on an `aarch64-linux` machine (or on `x86_64-linux` with binfmt emulation enabled) and flash it to the microSD card:

```bash
nix build .#packages.aarch64-linux.raspberrypi-sd
zstdcat result/sd-image/*.img.zst | sudo dd of=/dev/sdX bs=4M status=progress oflag=sync
```

Ethernet works over DHCP on first boot. To connect over Wi-Fi (`NetworkManager` is enabled):

```bash
nmcli device wifi connect "<SSID>" password "<PASSWORD>"
```

## Automated install with disko and bootstrap

### Prerequisites

1. Back up personal data, `~/.ssh`, and browser profiles before wiping any disk.
2. In UEFI firmware settings, enable UEFI boot and AHCI storage mode, and disable Secure Boot until after the first NixOS install completes.
3. Boot the custom rescue ISO or an official NixOS live ISO and connect to the internet:

```bash
# NetworkManager (graphical ISO / custom rescue ISO)
nmcli device wifi connect "<SSID>" password "<PASSWORD>"

# iwd (official minimal ISO)
iwctl
# station wlan0 scan -> station wlan0 get-networks -> station wlan0 connect "<SSID>"
```

### Run `bootstrap.sh`

Review `nixos/hosts/<host>/_disko.nix` to confirm the target `device` path (for example `/dev/nvme0n1` or `/dev/sda`), edit `nixos/settings.nix` if you want a different username, locale, or keyboard layout, then run the installer.

> [!CAUTION]
> Passing `--disko` invokes `disko --mode destroy,format,mount`, which erases the disk declared in `nixos/hosts/<host>/_disko.nix`. Verify the device path with `lsblk` before confirming.

```bash
nix-shell -p git --run "git clone https://github.com/lilvirgola/nixconf.git /tmp/nixconf"
cd /tmp/nixconf
./bootstrap.sh --host server --disko
```

When installation finishes, reboot and remove the USB drive.

## Manual partitioning and install

Use this path if you do not want `disko` to wipe the whole drive. The subvolume layout below matches `nixos/hosts/desktop/_disko.nix` and `nixos/hosts/laptop/_disko.nix`.

### 1. Partition and format

> [!CAUTION]
> Double-check `$DISK` with `lsblk` before running `parted` or `mkfs`.

```bash
lsblk
DISK="/dev/nvme0n1"
# NVMe drives use ${DISK}p1 / ${DISK}p2; SATA drives use ${DISK}1 / ${DISK}2.

parted "$DISK" -- mklabel gpt
parted "$DISK" -- mkpart ESP fat32 1MiB 1025MiB
parted "$DISK" -- set 1 esp on
parted "$DISK" -- mkpart primary 1025MiB 100%

mkfs.vfat -F 32 -n BOOT "${DISK}p1"
```

Create a plain Btrfs root (or open a LUKS container with `cryptsetup luksFormat` and `cryptsetup open` first, and optionally add a swap partition as in `nixos/hosts/laptop/_disko.nix`):

```bash
mkfs.btrfs -f -L nixos "${DISK}p2"

mount "${DISK}p2" /mnt
btrfs subvolume create /mnt/root
btrfs subvolume create /mnt/home
btrfs subvolume create /mnt/nix
btrfs subvolume create /mnt/log
umount /mnt
```

### 2. Mount subvolumes and install

```bash
mount -o compress=zstd:1,noatime,subvol=root "${DISK}p2" /mnt
mkdir -p /mnt/{home,nix,var/log,boot}
mount -o compress=zstd:1,noatime,subvol=home "${DISK}p2" /mnt/home
mount -o compress=zstd:1,noatime,subvol=nix "${DISK}p2" /mnt/nix
mount -o compress=zstd:1,noatime,subvol=log "${DISK}p2" /mnt/var/log
mount -o fmask=0077,dmask=0077 "${DISK}p1" /mnt/boot

mkdir -p /mnt/etc/nixos
nix-shell -p git --run "git clone https://github.com/lilvirgola/nixconf.git /mnt/etc/nixos"
cd /mnt/etc/nixos

nixos-generate-config --root /mnt
./bootstrap.sh --host laptop
```

`bootstrap.sh` wraps the generated hardware configuration into `flake.nixosModules.<host>Hardware`, stages files in Git, runs `nixos-install --flake .#<host>`, and prompts for the user password. Once done, unmount and reboot:

```bash
umount -R /mnt
reboot
```

## Enabling Secure Boot (Lanzaboote) and EAC

Hosts that import `secureBoot` (`laptop`) sign unified kernel images with `sbctl` and support `eacnix` (`eac` specialisation). If you are reinstalling on fresh firmware without existing `/var/lib/sbctl` keys:

1. Boot into the installed system and generate Secure Boot keys:

   ```bash
   sudo sbctl create-keys
   sudo sbctl status
   ```

2. Reboot into UEFI firmware settings, clear existing Secure Boot keys to enter Setup Mode, and keep Secure Boot disabled for one more boot.
3. Rebuild so Lanzaboote signs the UKIs (`nh os switch` or `sudo nixos-rebuild switch --flake .#laptop`).
4. Enroll your keys alongside Microsoft's keys (needed for option ROMs and firmware updates):

   ```bash
   sudo sbctl enroll-keys --microsoft
   ```

5. Reboot, enable Secure Boot in UEFI settings, and verify after login:

   ```bash
   sudo sbctl status
   eacnix-check
   ```

Use the Noctalia session menu (`Ctrl + Alt + P` or `SUPER + Shift + E`, action `6`) or run `eac-toggle-reboot` to reboot into the compliant `eac` specialisation and back.

## Post-install verification

```bash
# 1. Confirm nh targets ~/nixconf and the active host
nh os test

# 2. Hybrid graphics (laptop)
nvidia-smi
nvidia-offload glxinfo | grep "OpenGL renderer"

# 3. On-demand Ollama (stopped at boot so idle VRAM stays 0)
ollama-stat
ollama-up
ollama-down

# 4. VPNs and peripherals
sudo tailscale up
mullvad status
dualsensectl battery

# 5. Load an SSH key from Bitwarden into ssh-agent (1h TTL)
ssh-vault-load
```

To restore personal data from an external drive:

```bash
sudo mkdir -p /media/backup
sudo mount /dev/sdX1 /media/backup
cp -r /media/backup/.ssh ~/.ssh
chmod 700 ~/.ssh && chmod 600 ~/.ssh/*
rsync -avh --progress /media/backup/projects/ ~/projects/
```
