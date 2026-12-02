{...}: {
  perSystem = {
    pkgs,
    lib,
    self',
    ...
  }: let
    kb = import ../../wrappedPrograms/_keybindings.nix {inherit pkgs lib self';};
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
        grim
        slurp
        swappy
      ];
      runtimeEnv = {
        KEYHINTS_ITEMS_FILE = "${itemsFile}";
        KEYHINTS_ROFI_THEME = "${./theme.rasi}";
      };
      text = builtins.readFile ./keyhints.sh;
    };
  };
}
