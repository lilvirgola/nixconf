{
  self,
  inputs,
  ...
}: {
  flake.nixosModules.raspberrypiConfiguration = {
    config,
    pkgs,
    lib,
    ...
  }: {
    imports = [
      (inputs.nixpkgs + "/nixos/modules/installer/sd-card/sd-image-aarch64.nix")
      inputs.nixos-hardware.nixosModules.raspberry-pi-4
      self.nixosModules.core
      self.nixosModules.hardening
      self.nixosModules.homeManagerCore
      self.nixosModules.tailscale
      self.nixosModules.podman
    ];

    nixpkgs.hostPlatform = lib.mkDefault "aarch64-linux";
    networking.hostName = "raspberrypi";
    networking.networkmanager.enable = true;

    # Hardened SSH: key-only auth (keys centralized in nixos/settings.nix) and no initial password
    users.users.${config.custom.username} = {
      extraGroups = ["networkmanager"];
      initialPassword = lib.mkForce null;
    };
    services.openssh.settings.PasswordAuthentication = false;

    # sd-image.nix enables all-hardware (Rockchip/Allwinner modules like dw-hdmi that don't
    # exist in linux_rpi4) and profiles/base.nix enables ZFS (unnecessary kernel module build).
    hardware.enableAllHardware = lib.mkForce false;
    boot.supportedFilesystems.zfs = lib.mkForce false;
    boot.initrd.availableKernelModules = [
      "vc4"
      "uas"
    ];

    networking.firewall = {
      enable = true;
      allowedTCPPorts = [22];
      trustedInterfaces = ["tailscale0"];
    };

    hardware.enableRedistributableFirmware = true;

    environment.systemPackages = with pkgs; [
      libraspberrypi
      raspberrypi-eeprom
      htop
      tmux
      ncdu
    ];
  };
}
