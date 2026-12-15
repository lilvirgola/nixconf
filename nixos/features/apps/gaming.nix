{inputs, ...}: {
  flake.nixosModules.gaming = {
    config,
    lib,
    pkgs,
    ...
  }: let
    chiakiNg = pkgs.chiaki-ng.overrideAttrs (old: {
      # Upstream nixpkgs wraps nanopb_generator.py in a bash wrapper; execute it directly instead of via python3.
      postPatch =
        (old.postPatch or "")
        + ''
          substituteInPlace lib/protobuf/CMakeLists.txt \
            --replace-fail 'COMMAND ''${GEN_PREFIX} "''${PYTHON_EXECUTABLE}" "''${NANOPB_GENERATOR_PY}"' \
                           'COMMAND ''${GEN_PREFIX} "''${NANOPB_GENERATOR_PY}"'
        '';
    });
  in {
    imports = [
      inputs.nix-gaming.nixosModules.platformOptimizations
    ];

    programs.steam = {
      enable = true;
      remotePlay.openFirewall = lib.mkDefault false;
      dedicatedServer.openFirewall = false;
      gamescopeSession.enable = true;
      extraCompatPackages = with pkgs; [
        proton-ge-bin
      ];
    };

    programs.gamemode.enable = true;
    users.users.${config.custom.username}.extraGroups = ["gamemode"];

    environment.systemPackages = with pkgs; [
      heroic
      lutris
      chiakiNg
      prismlauncher
      mangohud
      protontricks
      winetricks
      wineWow64Packages.waylandFull
    ];
  };
}
