{
  flake.nixosModules.podman = {
    config,
    lib,
    pkgs,
    ...
  }: {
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
    users.users.${config.custom.username}.linger = lib.mkDefault true;

    environment.systemPackages = with pkgs; [
      podman-compose
    ];
  };
}
