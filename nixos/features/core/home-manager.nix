{
  self,
  inputs,
  ...
}: {
  flake.nixosModules.homeManagerCore = {config, ...}: {
    imports = [
      inputs.home-manager.nixosModules.home-manager
    ];

    home-manager = {
      useGlobalPkgs = true;
      useUserPackages = true;
      backupFileExtension = "hm-bak";

      users.${config.custom.username} = {
        imports = [
          ../../../home/core.nix
        ];
      };
    };

    # Prevent dconfSettings activation inside its ephemeral dbus-run-session from
    # spawning gvfsd-fuse and mounting an orphaned ~/.gvfs during boot.
    systemd.services."home-manager-${config.custom.username}".environment = {
      GIO_USE_VFS = "local";
      GVFS_DISABLE_FUSE = "1";
    };
  };

  flake.nixosModules.homeManagerDesktop = {config, ...}: {
    imports = [
      self.nixosModules.homeManagerCore
    ];

    home-manager.users.${config.custom.username}.imports = [
      ../../../home/desktop.nix
    ];
  };
}
