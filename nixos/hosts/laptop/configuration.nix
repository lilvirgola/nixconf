{self, ...}: {
  flake.nixosModules.laptopConfiguration = {pkgs, ...}: {
    imports = [
      self.nixosModules.laptopHardware
      self.nixosModules.core
      self.nixosModules.desktop
      self.nixosModules.mangowm
      self.nixosModules.wireguard
      self.nixosModules.laptopFeatures
      self.nixosModules.nvidia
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
      self.nixosModules.vr
      self.nixosModules.android
    ];

    networking.hostName = "laptop";

    # Disable SSH server daemon on laptop by default
    services.openssh.enable = false;

    # UEFI Bootloader
    boot.loader.systemd-boot.enable = true;
    boot.loader.systemd-boot.configurationLimit = 10;
    boot.loader.efi.canTouchEfiVariables = true;

    # Use latest kernel
    boot.kernelPackages = pkgs.linuxPackages_latest;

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
