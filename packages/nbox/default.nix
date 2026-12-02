{...}: {
  perSystem = {
    pkgs,
    lib,
    ...
  }: {
    packages.nbox = pkgs.python3Packages.buildPythonApplication {
      pname = "nbox";
      version = "0.1.0";
      pyproject = true;
      src = ./.;

      build-system = [pkgs.python3Packages.setuptools];

      dependencies = with pkgs.python3Packages; [
        rich
        questionary
      ];

      nativeCheckInputs = [pkgs.python3Packages.pytestCheckHook];

      postInstall = ''
        mkdir -p $out/share/nbox/nix
        cp ${./nix/_oci.nix} $out/share/nbox/nix/_oci.nix
        cp ${./nix/_vm.nix} $out/share/nbox/nix/_vm.nix
      '';

      makeWrapperArgs = [
        "--set"
        "NBOX_NIX_DIR"
        "${placeholder "out"}/share/nbox/nix"
        "--prefix"
        "PATH"
        ":"
        (lib.makeBinPath (with pkgs; [
          nix
          git
          bubblewrap
          coreutils
          gnutar
          gzip
        ]))
      ];

      meta = {
        description = "Flake workspace companion CLI for containers, ephemeral KVM VMs, sandboxes, Compose, CI, and diagnostics";
        mainProgram = "nbox";
      };
    };
  };
}
