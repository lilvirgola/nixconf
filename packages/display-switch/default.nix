{...}: {
  perSystem = {pkgs, ...}: {
    packages.display-switch = pkgs.writeShellApplication {
      name = "display-switch";
      runtimeInputs = with pkgs; [
        rofi
        wlr-randr
        wl-mirror
        jq
        procps
        coreutils
        libnotify
      ];
      runtimeEnv = {
        DISPLAY_SWITCH_ROFI_THEME = "${./theme.rasi}";
      };
      text = builtins.readFile ./display-switch.sh;
    };
  };
}
