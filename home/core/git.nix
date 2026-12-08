{osConfig, ...}: {
  programs.git = {
    enable = true;
    settings = {
      user = {
        name = osConfig.custom.git.userName;
        email = osConfig.custom.git.userEmail;
      };
      init.defaultBranch = osConfig.custom.git.defaultBranch;
    };
  };
}
