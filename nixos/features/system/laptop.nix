{
  flake.nixosModules.laptopFeatures = {pkgs, ...}: {
    hardware.enableRedistributableFirmware = true;

    # Bluetooth & Blueman manager
    hardware.bluetooth = {
      enable = true;
      powerOnBoot = true;
    };
    services.blueman.enable = true;

    # Filesystem drivers: Btrfs and NTFS (for external drives)
    boot.supportedFilesystems = ["btrfs" "ntfs"];

    # Power management & Lid switch
    services.logind.settings.Login = {
      HandleLidSwitch = "suspend-then-hibernate";
      HandleLidSwitchDocked = "ignore";
    };

    environment.systemPackages = with pkgs; [
      acpi
    ];
  };
}
