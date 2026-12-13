{
  flake.nixosModules.opensnitch = {pkgs, ...}: {
    # Interactive per-process outbound firewall (GUI autostarted in MangoWM/Niri)
    services.opensnitch.enable = true;
    environment.systemPackages = with pkgs; [
      opensnitch-ui
    ];
  };
}
