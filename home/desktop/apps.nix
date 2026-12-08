{osConfig, ...}: let
  inherit (osConfig.custom) apps;
in {
  xdg.configFile = {
    "zathura/zathurarc".text = ''
      set synctex true
      set synctex-editor-command "antigravity --goto %{input}:%{line}"
      set selection-clipboard clipboard
    '';

    "xfce4/helpers.rc".text = ''
      TerminalEmulator=${apps.terminal}
      TerminalEmulatorDismissed=true
    '';

    # apparently exo is being deprecated, so this should work without deps
    "Thunar/uca.xml".text = ''
      <?xml version="1.0" encoding="UTF-8"?>
      <actions>
      <action>
        <icon>utilities-terminal</icon>
        <name>Open Terminal Here</name>
        <submenu></submenu>
        <unique-id>1793734689284411-1</unique-id>
        <command>${apps.terminal} --working-directory %f</command>
        <description>Open terminal in selected directory</description>
        <range></range>
        <patterns>*</patterns>
        <startup-notify/>
        <directories/>
      </action>
      </actions>
    '';

    "kitty/ssh.conf".source = ../../assets/kitty/ssh.conf;
    "kitty/remote_aliases.sh".source = ../../assets/kitty/remote_aliases.sh;
    "kitty/templates" = {
      source = ../../assets/kitty/templates;
      recursive = true;
    };
  };

  home.sessionVariables = {
    BROWSER = apps.browser;
    EDITOR = apps.editor;
    TERMINAL = apps.terminal;
  };
}
