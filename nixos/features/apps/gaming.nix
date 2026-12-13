{inputs, ...}: {
  flake.nixosModules.gaming = {
    config,
    lib,
    pkgs,
    ...
  }: {
    imports = [
      inputs.nix-gaming.nixosModules.platformOptimizations
    ];

    programs.steam = {
      enable = true;
      remotePlay.openFirewall = lib.mkDefault false;
      dedicatedServer.openFirewall = false;
      gamescopeSession.enable = true;
      extraCompatPackages = with pkgs; [
        proton-ge-bin
      ];
    };

    programs.gamemode.enable = true;
    users.users.${config.custom.username}.extraGroups = ["gamemode"];

    environment.systemPackages = with pkgs; [
      heroic
      lutris
      chiaki-ng
      prismlauncher
      mangohud
      protontricks
      winetricks
      wineWow64Packages.waylandFull
    ];
  };
}
