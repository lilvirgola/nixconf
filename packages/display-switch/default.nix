{...}: {
  perSystem = {
    pkgs,
    lib,
    ...
  }: {
    packages.display-switch = pkgs.python3Packages.buildPythonApplication {
      pname = "display-switch";
      version = "0.2.0";
      pyproject = true;
      src = ./.;

      build-system = [pkgs.python3Packages.setuptools];

      nativeCheckInputs = [
        pkgs.python3Packages.pytestCheckHook
      ];

      makeWrapperArgs = [
        "--prefix"
        "PATH"
        ":"
        (lib.makeBinPath (with pkgs; [
          rofi
          wlr-randr
          wl-mirror
          libnotify
          procps
        ]))
        "--set-default"
        "DISPLAY_SWITCH_ROFI_THEME"
        "${./theme.rasi}"
      ];

      meta = {
        description = "Modular Wayland multi-monitor layout, mirror, and profile switcher";
        mainProgram = "display-switch";
      };
    };
  };
}
