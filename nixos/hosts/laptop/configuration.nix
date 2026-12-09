{self, ...}: {
  flake.nixosModules.laptopConfiguration = {pkgs, ...}: {
    imports = [
      self.nixosModules.laptopHardware
      self.nixosModules.core
      self.nixosModules.hardening
      self.nixosModules.desktop
      self.nixosModules.mangowm
      self.nixosModules.wireguard
      self.nixosModules.laptopFeatures
      self.nixosModules.nvidia
      self.nixosModules.secureBoot
      self.nixosModules.tailscale
      self.nixosModules.mullvad
      self.nixosModules.ollama
      self.nixosModules.virtualisation
      self.nixosModules.printing
      self.nixosModules.gamingHardware
      self.nixosModules.desktopApps
      self.nixosModules.dev
      self.nixosModules.security
      self.nixosModules.gaming
      self.nixosModules.emulation
      self.nixosModules.eac
      self.nixosModules.vr
      self.nixosModules.android
    ];

    networking.hostName = "laptop";

    # Disable SSH server daemon on laptop by default
    services.openssh.enable = false;

    # UEFI Bootloader
    boot.loader.systemd-boot.enable = true;
    boot.loader.systemd-boot.configurationLimit = 10;
    boot.loader.systemd-boot.editor = false;
    boot.loader.efi.canTouchEfiVariables = true;

    # Use latest kernel
    boot.kernelPackages = pkgs.linuxPackages_latest;

    # Skip waiting for NetworkManager-wait-online at boot (saves ~8s; Tailscale handles link events dynamically)
    systemd.services.NetworkManager-wait-online.enable = false;

    # Laptop Hybrid Graphics PRIME Offload + RTD3 finegrained power management
    hardware.nvidia = {
      powerManagement.finegrained = true;
      prime = {
        offload = {
          enable = true;
          enableOffloadCmd = true;
        };
        amdgpuBusId = "PCI:5:0:0";
        nvidiaBusId = "PCI:1:0:0";
      };
    };

    # NVMe LUKS TRIM + lower-latency workqueue bypass, and compressed Btrfs mounts
    boot.initrd.luks.devices."luks-dabd16a8-fa9a-45a8-88d6-5f4b16409675" = {
      allowDiscards = true;
      bypassWorkqueues = true;
    };

    fileSystems."/".options = ["compress=zstd:1" "noatime"];
    fileSystems."/nix".options = ["compress=zstd:1" "noatime"];
    fileSystems."/home".options = ["compress=zstd:1" "noatime"];

    # Firmware updates, NVMe SMART monitoring, and monthly Btrfs checksum scrub
    services.fwupd.enable = true;
    services.smartd.enable = true;
    services.btrfs.autoScrub = {
      enable = true;
      interval = "monthly";
      fileSystems = ["/"];
    };

    # Encrypted swap partition (nvme0n1p3, 33.8 GiB) for hibernation.
    # systemd-cryptsetup caches the passphrase in the kernel keyring so matching
    # LUKS passphrases unlock root and swap with a single boot prompt.
    boot.initrd.luks.devices."luks-b3dad286-c971-4b95-adc8-7a86b924b149".device = "/dev/disk/by-uuid/b3dad286-c971-4b95-adc8-7a86b924b149";

    swapDevices = [
      {
        device = "/dev/mapper/luks-b3dad286-c971-4b95-adc8-7a86b924b149";
        priority = 0;
      }
    ];

    boot.resumeDevice = "/dev/mapper/luks-b3dad286-c971-4b95-adc8-7a86b924b149";
  };
}
