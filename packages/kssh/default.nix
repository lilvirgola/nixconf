{...}: {
  perSystem = {pkgs, ...}: {
    packages.kssh = pkgs.python3Packages.buildPythonApplication {
      pname = "kssh";
      version = "0.1.0";
      pyproject = true;
      src = ./.;

      build-system = [pkgs.python3Packages.setuptools];

      dependencies = with pkgs.python3Packages; [
        rich
        questionary
      ];

      nativeCheckInputs = [pkgs.python3Packages.pytestCheckHook];

      meta = {
        description = "Kitty SSH Kitten interactive connection and profile manager";
        mainProgram = "kssh";
      };
    };
  };
}
