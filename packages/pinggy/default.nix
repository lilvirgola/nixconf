{...}: {
  perSystem = {
    pkgs,
    lib,
    system,
    ...
  }: let
    version = "0.7.1";
    sources = {
      x86_64-linux = {
        url = "https://github.com/Pinggy-io/cli-js/releases/download/v${version}/pinggy-linux-x64";
        hash = "sha256-rOcS036UwU6hFc/jqnOQecXCdU5S+Aa0VK20/VxvbzU=";
      };
      aarch64-linux = {
        url = "https://github.com/Pinggy-io/cli-js/releases/download/v${version}/pinggy-linux-arm64";
        hash = "sha256-ZdMaM6yxPOkrn+3jhFir5xbRwsZO+a19IKNsBLNe0Ps=";
      };
    };
  in {
    packages = lib.optionalAttrs (sources ? ${system}) {
      pinggy = pkgs.stdenvNoCC.mkDerivation {
        pname = "pinggy";
        inherit version;
        src = pkgs.fetchurl sources.${system};

        dontUnpack = true;
        dontPatchELF = true;
        dontStrip = true;

        installPhase = ''
          install -Dm755 $src $out/bin/pinggy
        '';

        meta = {
          description = "Pinggy CLI for HTTP, TCP, and UDP tunneling";
          homepage = "https://pinggy.io";
          mainProgram = "pinggy";
          platforms = builtins.attrNames sources;
        };
      };
    };
  };
}
