{...}: {
  perSystem = {
    pkgs,
    lib,
    ...
  }: {
    packages.bootstrap = pkgs.python3Packages.buildPythonApplication {
      pname = "bootstrap";
      version = "0.1.0";
      pyproject = true;
      src = ./.;

      build-system = [pkgs.python3Packages.setuptools];

      dependencies = with pkgs.python3Packages; [
        rich
        questionary
      ];

      nativeCheckInputs = with pkgs; [
        git
        python3Packages.pytestCheckHook
      ];

      makeWrapperArgs = [
        "--prefix"
        "PATH"
        ":"
        (lib.makeBinPath (with pkgs; [
          git
          nix
          coreutils
          util-linux
        ]))
      ];

      meta = {
        description = "Modular NixOS host bootstrap, provisioning, and scaffolding CLI";
        mainProgram = "bootstrap";
      };
    };
  };
}
