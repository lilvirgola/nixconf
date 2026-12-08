{
  xdg.configFile."fastfetch/config.jsonc".source = ../../assets/fastfetch/config-compact-no-source.jsonc;

  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
  };

  programs.fzf = {
    enable = true;
    enableZshIntegration = true;
  };

  programs.zoxide = {
    enable = true;
    enableZshIntegration = true;
  };
}
