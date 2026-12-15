{...}: {
  perSystem = {
    pkgs,
    lib,
    system,
    ...
  }: let
    version = "2.1.0";
    sources = {
      x86_64-linux = {
        url = "https://github.com/playit-cloud/playit-agent/releases/download/v${version}/playit-linux-amd64";
        hash = "sha256-hvNsKV8oG1dSacIW1YJoxOvbfvp/6dASVCKVzH0EPiQ=";
      };
      aarch64-linux = {
        url = "https://github.com/playit-cloud/playit-agent/releases/download/v${version}/playit-linux-aarch64";
        hash = "sha256-tyclpidoXgBkujxczzrFukUnhiDj/Bu6G7XZ+OxApTg=";
      };
    };
  in {
    packages = lib.optionalAttrs (sources ? ${system}) {
      playit = pkgs.stdenvNoCC.mkDerivation {
        pname = "playit";
        inherit version;
        src = pkgs.fetchurl sources.${system};

        dontUnpack = true;
        dontPatchELF = true;
        dontStrip = true;

        installPhase = ''
          install -Dm755 $src $out/bin/playit
        '';

        meta = {
          description = "playit.gg tunneling agent for persistent public TCP and UDP endpoints";
          homepage = "https://playit.gg";
          mainProgram = "playit";
          platforms = builtins.attrNames sources;
        };
      };
    };
  };
}
