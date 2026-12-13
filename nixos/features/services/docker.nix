{
  flake.nixosModules.docker = {config, ...}: {
    # Note: granting the `docker` group is root-equivalent. Prefer `podman` for rootless deployments.
    virtualisation.docker = {
      enable = true;
      liveRestore = true;
      autoPrune = {
        enable = true;
        dates = "weekly";
      };
    };
    users.users.${config.custom.username}.extraGroups = ["docker"];
  };
}
