{
  self,
  inputs,
  ...
}: {
  flake.nixosModules.vmConfiguration = {
    config,
    pkgs,
    lib,
    ...
  }: {
    imports = [
      self.nixosModules.vmHardware
      self.nixosModules.core
      self.nixosModules.desktop
      self.nixosModules.mangowm
      self.nixosModules.wireguard
      self.nixosModules.desktopApps
      self.nixosModules.dev
      self.nixosModules.security
      inputs.vscode-server.nixosModules.default
    ];

    services.vscode-server.enable = true;
    services.qemuGuest.enable = true;
    services.spice-vdagentd.enable = true;

    # Bootloader.
    boot.loader.grub.enable = true;
    boot.loader.grub.device = "/dev/vda";
    boot.loader.grub.useOSProber = true;
    boot.loader.grub.configurationLimit = 10;

    # Use latest kernel.
    boot.kernelPackages = pkgs.linuxPackages_latest;

    networking.hostName = "vm";

    # Set initial VM user password on first boot (lock root login)
    users.users.${config.custom.username}.initialPassword = lib.mkForce "nixos";
    users.users."root".hashedPassword = "!";

    # VM runner configuration (applied when running ./result/bin/run-nixos-vm)
    virtualisation.vmVariant = {
      virtualisation.memorySize = 4096; # 4 GiB RAM instead of default 1 GiB
      virtualisation.cores = 4; # 4 CPU cores
      virtualisation.qemu.options = [
        "-vga"
        "virtio"
      ];
    };

    # Fix display, software rasterizer & cursor in QEMU with wlroots compositors
    environment.sessionVariables = {
      WLR_NO_HARDWARE_CURSORS = "1";
      WLR_RENDERER_ALLOW_SOFTWARE = "1";
    };
  };
}
