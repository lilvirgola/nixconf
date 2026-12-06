{inputs, ...}: {
  flake.nixosModules.secureBoot = {
    lib,
    pkgs,
    ...
  }: {
    imports = [
      inputs.lanzaboote.nixosModules.lanzaboote
    ];

    # Lanzaboote replaces nixpkgs' systemd-boot module with signed UKIs
    boot.loader.systemd-boot.enable = lib.mkForce false;

    boot.lanzaboote = {
      enable = true;
      pkiBundle = "/var/lib/sbctl";
      # Keep UKI count bounded on 1 GiB ESPs (especially alongside eacnix)
      configurationLimit = lib.mkDefault 5;
    };

    environment.systemPackages = with pkgs; [
      sbctl
    ];
  };
}
