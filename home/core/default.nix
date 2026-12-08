{osConfig, ...}: {
  home.username = osConfig.custom.username;
  home.homeDirectory = "/home/${osConfig.custom.username}";
  home.stateVersion = osConfig.system.stateVersion;

  programs.home-manager.enable = true;
}
