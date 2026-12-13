{...}: {
  perSystem = {
    pkgs,
    lib,
    self',
    ...
  }: let
    kb = import ../../wrappedPrograms/_keybindings.nix {inherit pkgs lib self';};
    helpers = import ../../wrappedPrograms/_helpers.nix {inherit pkgs lib;};
    itemsFile = pkgs.writeText "keyhints-items.txt" (builtins.concatStringsSep "\n" kb.keyhintsItems);
  in {
    packages.keyhints = pkgs.writeShellApplication {
      name = "keyhints";
      runtimeInputs = with pkgs; [
        rofi
        yad
        procps
        coreutils
        libnotify
        self'.packages.force-kill
      ];
      runtimeEnv = {
        KEYHINTS_ITEMS_FILE = "${itemsFile}";
        KEYHINTS_ROFI_THEME = "${./theme.rasi}";
        KEYHINTS_SCREENSHOT_SWAPPY = "${helpers.screenshotSwappy}";
        KEYHINTS_SCREENSHOT_FULL = "${helpers.screenshotFull}";
        KEYHINTS_SCREENSHOT_AREA = "${helpers.screenshotArea}";
      };
      text = builtins.readFile ./keyhints.sh;
    };
  };
}
