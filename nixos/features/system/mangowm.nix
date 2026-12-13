{self, ...}: {
  flake.nixosModules.mangowm = {pkgs, ...}: {
    imports = [
      self.nixosModules.displayManager
      self.nixosModules.noctalia
    ];

    environment.systemPackages = with pkgs; [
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
