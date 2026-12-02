{
  flakeDir,
  system ? builtins.currentSystem,
  target ? "devShell",
  name ? "nbox-app",
  tag ? "latest",
}: let
  projectFlake = builtins.getFlake ("path:" + flakeDir);
  nixpkgs = projectFlake.inputs.nixpkgs or (builtins.getFlake "nixpkgs");
  pkgs = nixpkgs.legacyPackages.${system};
  inherit (pkgs) lib;

  devShell =
    projectFlake.devShells.${system}.default
    or (throw "Flake at '${flakeDir}' does not define devShells.${system}.default");

  shellPackages = lib.filter lib.isDerivation (
    (devShell.nativeBuildInputs or [])
    ++ (devShell.buildInputs or [])
    ++ (devShell.propagatedBuildInputs or [])
    ++ (devShell.propagatedNativeBuildInputs or [])
  );

  packageTarget =
    projectFlake.packages.${system}.default
    or (throw "Flake at '${flakeDir}' does not define packages.${system}.default");

  selectedPkgs =
    if target == "package"
    then [packageTarget]
    else if target == "devShell"
    then shellPackages
    else throw "Unsupported nbox OCI target '${target}' (expected 'devShell' or 'package')";
in
  pkgs.dockerTools.buildLayeredImage {
    name = lib.toLower name;
    inherit tag;
    contents =
      [
        pkgs.bashInteractive
        pkgs.coreutils
        pkgs.cacert
        pkgs.tzdata
      ]
      ++ selectedPkgs;
    config = {
      WorkingDir = "/workspace";
      Cmd = ["${pkgs.bashInteractive}/bin/bash"];
      Env = [
        "SSL_CERT_FILE=${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
        "PATH=/bin:/usr/bin"
        "TERM=xterm-256color"
      ];
    };
  }
