{self, ...}: {
  flake.nixosModules.mangowm = {pkgs, ...}: {
    imports = [
      self.nixosModules.noctalia
    ];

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
      rofi
    ];

    programs.mango = {
      enable = true;
      package = self.packages.${pkgs.stdenv.hostPlatform.system}.myMango;
    };

    # Configure wlroots desktop portal for seamless screensharing in MangoWM
    xdg.portal = {
      enable = true;
      wlr = {
        enable = true;
        settings = {
          screencast = {
            max_fps = 60;
            chooser_type = "simple";
            chooser_cmd = "${pkgs.slurp}/bin/slurp -f 'Monitor: %o' -or";
          };
        };
      };
    };
  };
}
