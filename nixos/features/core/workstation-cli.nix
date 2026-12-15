{self, ...}: {
  flake.nixosModules.workstationCli = {
    config,
    pkgs,
    lib,
    ...
  }: {
    # Fast nixos-rebuild wrapper with NOM output, nvd diffs, and automatic flake targeting
    programs.nh = {
      enable = true;
      flake = "/home/${config.custom.username}/nixconf";
      clean = {
        enable = true;
        extraArgs = "--keep-since 7d --keep 5";
        dates = "weekly";
      };
    };
    nix.gc.automatic = lib.mkForce false;

    environment.systemPackages = with pkgs; [
      fastfetch
      lolcat
      gh
      gnupg
      pinentry-curses
      rbw
      bitwarden-cli
      lynis
      p7zip
      self.packages.${pkgs.stdenv.hostPlatform.system}.ninit
      self.packages.${pkgs.stdenv.hostPlatform.system}.nbox
      self.packages.${pkgs.stdenv.hostPlatform.system}.kssh
      self.packages.${pkgs.stdenv.hostPlatform.system}.ssh-vault
      self.packages.${pkgs.stdenv.hostPlatform.system}.pinggy
      self.packages.${pkgs.stdenv.hostPlatform.system}.playit
    ];

    programs.nix-ld = {
      enable = true;
      libraries = with pkgs; [
        stdenv.cc.cc
        zlib
        zstd
        xz
        bzip2
        openssl
        curl
        glib
        libxml2
        sqlite
        ncurses
        expat
        util-linux
      ];
    };

    services.envfs.enable = true;
  };
}
