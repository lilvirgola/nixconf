{...}: {
  perSystem = {pkgs, ...}: {
    packages.force-kill = pkgs.writeShellApplication {
      name = "force-kill";
      runtimeInputs = with pkgs; [
        coreutils
        gawk
        gnugrep
        procps
        jq
        rofi
        libnotify
      ];
      runtimeEnv = {
        FORCE_KILL_ROFI_THEME = "${./theme.rasi}";
      };
      text = builtins.readFile ./force-kill.sh;
    };
  };
}
