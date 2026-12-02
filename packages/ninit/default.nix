{...}: {
  perSystem = {
    pkgs,
    lib,
    ...
  }: {
    packages.ninit = pkgs.python3Packages.buildPythonApplication {
      pname = "ninit";
      version = "0.1.0";
      pyproject = true;
      src = ./.;

      build-system = [pkgs.python3Packages.setuptools];

      dependencies = with pkgs.python3Packages; [
        rich
        questionary
      ];

      nativeCheckInputs = [pkgs.python3Packages.pytestCheckHook];

      makeWrapperArgs = [
        "--prefix"
        "PATH"
        ":"
        (lib.makeBinPath (with pkgs; [
          git
          nix
          direnv
          coreutils
        ]))
      ];

      meta = {
        description = "Automated Nix flake project scaffolder and template manager";
        mainProgram = "ninit";
      };
    };
  };
}
