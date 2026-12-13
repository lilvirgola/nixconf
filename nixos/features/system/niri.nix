{self, ...}: {
  flake.nixosModules.niri = {pkgs, ...}: {
    imports = [
      self.nixosModules.displayManager
      self.nixosModules.noctalia
    ];

    environment.systemPackages = with pkgs; [
      rofi
    ];

    programs.niri = {
      enable = true;
      package = self.packages.${pkgs.stdenv.hostPlatform.system}.myNiri;
    };
  };
}
