{
  flake.nixosModules.displayManager = {pkgs, ...}: {
    # Run SDDM on Wayland with KWin so multi-monitor setups and sddm-astronaut-theme
    # render across all connected displays without an Xorg server.
    services.displayManager.sddm = {
      enable = true;
      wayland = {
        enable = true;
        compositor = "kwin";
      };
      package = pkgs.kdePackages.sddm;
      theme = "sddm-astronaut-theme";
      extraPackages = with pkgs.kdePackages; [
        qtsvg
        qtmultimedia
        qtvirtualkeyboard
      ];
    };

    environment.systemPackages = with pkgs; [
      sddm-astronaut
    ];
  };
}
