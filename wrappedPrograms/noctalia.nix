{...}: {
  perSystem = {pkgs, ...}: let
    makeSessionToml = label: glyph:
      pkgs.writeText "noctalia-session.toml" ''

        [shell.session]
        grid = false
        grid_columns = 3
        show_shortcuts = true

        [[shell.session.actions]]
        action = "lock"
        shortcut = "1"

        [[shell.session.actions]]
        action = "logout"
        shortcut = "2"

        [[shell.session.actions]]
        action = "lock_and_suspend"
        shortcut = "3"

        [[shell.session.actions]]
        action = "reboot"
        shortcut = "4"

        [[shell.session.actions]]
        action = "shutdown"
        shortcut = "5"
        variant = "destructive"

        [[shell.session.actions]]
        action = "command"
        label = "${label}"
        command = "eac-toggle-reboot"
        glyph = "${glyph}"
        shortcut = "6"
        variant = "default"
      '';

    makeConfigDir = suffix: sessionToml:
      pkgs.runCommand "noctalia-config-dir${suffix}" {} ''
        mkdir -p $out/noctalia
        substitute ${./noctalia.toml} $out/noctalia/config.toml \
          --replace-fail "@ASTRONAUT_WALLPAPER@" "${pkgs.sddm-astronaut}/share/sddm/themes/sddm-astronaut-theme/Backgrounds/astronaut.png"
        ${pkgs.lib.optionalString (sessionToml != null) "cat ${sessionToml} >> $out/noctalia/config.toml"}
      '';

    configDirBase = makeConfigDir "" null;
    configDirDaily = makeConfigDir "-daily" (makeSessionToml "Reboot to EAC" "device-gamepad-2");
    configDirEac = makeConfigDir "-eac" (makeSessionToml "Reboot to Daily" "reload");

    noctaliaWrapper = pkgs.writeShellScript "noctalia" ''
      export PATH="${pkgs.lib.makeBinPath (with pkgs; [zenity networkmanager])}:$PATH"
      if [ -z "''${NOCTALIA_CONFIG_HOME:-}" ]; then
        if command -v eac-toggle-reboot >/dev/null 2>&1; then
          if ${pkgs.gnugrep}/bin/grep -qw 'lockdown=integrity' /proc/cmdline; then
            export NOCTALIA_CONFIG_HOME="${configDirEac}"
          else
            export NOCTALIA_CONFIG_HOME="${configDirDaily}"
          fi
        else
          export NOCTALIA_CONFIG_HOME="${configDirBase}"
        fi
      fi
      exec "${pkgs.noctalia}/bin/noctalia" "$@"
    '';

    wrappedNoctalia =
      (pkgs.symlinkJoin {
        name = "noctalia-${pkgs.noctalia.version}";
        paths = [pkgs.noctalia];
        postBuild = ''
          rm "$out/bin/noctalia"
          install -m755 ${noctaliaWrapper} "$out/bin/noctalia"
        '';
      })
      .overrideAttrs (old: {
        meta =
          (old.meta or {})
          // {
            mainProgram = "noctalia";
          };
      });
  in {
    packages.myNoctalia = wrappedNoctalia;
  };
}
