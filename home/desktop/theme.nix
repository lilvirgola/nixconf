{
  pkgs,
  osConfig,
  ...
}: let
  inherit (osConfig.custom) theme;
  preferDark = theme.colorScheme == "dark";
in {
  gtk = {
    enable = true;
    theme.name = theme.gtkTheme;
    iconTheme.name = theme.iconTheme;
    cursorTheme = {
      name = theme.cursorTheme;
      size = theme.cursorSize;
    };
    gtk3.extraConfig = {
      gtk-application-prefer-dark-theme = preferDark;
    };
    gtk4.extraConfig = {
      gtk-application-prefer-dark-theme = preferDark;
    };
  };

  dconf.settings = {
    "org/gnome/desktop/interface" = {
      color-scheme =
        if preferDark
        then "prefer-dark"
        else "default";
    };
  };

  home.pointerCursor = {
    enable = true;
    name = theme.cursorTheme;
    package = pkgs.bibata-cursors;
    size = theme.cursorSize;
    gtk.enable = true;
    x11.enable = true;
  };
}
