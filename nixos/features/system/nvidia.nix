{
  flake.nixosModules.nvidia = {
    config,
    pkgs,
    lib,
    ...
  }: {
    custom.enableCuda = true;
    nixpkgs.config.nvidia.acceptLicense = true;

    # Accelerated Graphics Driver & 32-bit libraries for Steam/Wine
    hardware.graphics = {
      enable = true;
      enable32Bit = true;
      extraPackages = with pkgs; [
        nvidia-vaapi-driver
        libva-utils
      ];
    };

    services.xserver.videoDrivers = ["nvidia"];

    hardware.nvidia = {
      modesetting.enable = true;
      powerManagement.enable = true;
      powerManagement.finegrained = lib.mkDefault false;
      open = true;
      nvidiaSettings = true;
      package = config.boot.kernelPackages.nvidiaPackages.stable;
    };

    environment.systemPackages = with pkgs; [
      mesa-demos
    ];
  };
}
