{
  flake.nixosModules.laptopFeatures = {
    pkgs,
    lib,
    ...
  }: {
    hardware.enableRedistributableFirmware = true;
    hardware.cpu.amd.updateMicrocode = true;

    # Avoid freezing user sessions during sleep so FUSE daemons don't deadlock hibernation
    systemd.services =
      lib.genAttrs [
        "systemd-suspend"
        "systemd-hibernate"
        "systemd-hybrid-sleep"
        "systemd-suspend-then-hibernate"
      ] (_: {
        environment.SYSTEMD_SLEEP_FREEZE_USER_SESSIONS = "false";
      });

    # Bluetooth & Blueman manager
    hardware.bluetooth = {
      enable = true;
      powerOnBoot = true;
    };
    services.blueman.enable = true;

    # ELAN Fingerprint reader (04f3:0c4f)
    services.fprintd.enable = true;

    # Logitech Bolt / Unifying wireless receiver daemon & GUI (Solaar)
    hardware.logitech.wireless.enable = true;
    programs.solaar.enable = true;

    # Filesystem drivers: Btrfs and NTFS (for external drives)
    boot.supportedFilesystems = ["btrfs" "ntfs"];

    # Power management & Lid switch
    services.logind.settings.Login = {
      HandleLidSwitch = "suspend-then-hibernate";
      HandleLidSwitchDocked = "ignore";
    };

    systemd.sleep.settings.Sleep = {
      HibernateDelaySec = "1h";
    };

    environment.systemPackages = with pkgs; [
      acpi
    ];
  };
}
