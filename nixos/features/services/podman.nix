{
  flake.nixosModules.podman = {pkgs, ...}: {
    virtualisation.podman = {
      enable = true;
      dockerCompat = true;
      defaultNetwork.settings.dns_enabled = true;
      autoPrune = {
        enable = true;
        dates = "weekly";
      };
    };

    # Rootless user socket for docker-compose / act / distrobox without any root-equivalent group
    systemd.user.sockets.podman.wantedBy = ["sockets.target"];

    environment.systemPackages = with pkgs; [
      podman-compose
    ];
  };
}
