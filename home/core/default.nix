{osConfig, ...}: {
  imports = [
    ./cli.nix
    ./git.nix
    ./zsh
  ];

  home.username = osConfig.custom.username;
  home.homeDirectory = "/home/${osConfig.custom.username}";
  home.stateVersion = osConfig.system.stateVersion;

  programs.home-manager.enable = true;
}
