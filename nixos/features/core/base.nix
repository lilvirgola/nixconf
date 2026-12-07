{self, ...}: {
  flake.nixosModules.core = {
    config,
    pkgs,
    lib,
    ...
  }: {
    imports = [
      self.nixosModules.settings
    ];

    nix.gc = {
      automatic = true;
      dates = "weekly";
      options = "--delete-older-than 7d";
    };

    nix.optimise = {
      automatic = true;
      dates = ["weekly"];
    };

    nix.settings = {
      experimental-features = ["nix-command" "flakes"];
      min-free = 5 * 1024 * 1024 * 1024;
      max-free = 10 * 1024 * 1024 * 1024;
    };

    zramSwap.enable = true;

    time.timeZone = config.custom.timezone;
    i18n.defaultLocale = config.custom.locale;
    i18n.extraLocaleSettings = {
      LC_ADDRESS = config.custom.extraLocale;
      LC_IDENTIFICATION = config.custom.extraLocale;
      LC_MEASUREMENT = config.custom.extraLocale;
      LC_MONETARY = config.custom.extraLocale;
      LC_NAME = config.custom.extraLocale;
      LC_NUMERIC = config.custom.extraLocale;
      LC_PAPER = config.custom.extraLocale;
      LC_TELEPHONE = config.custom.extraLocale;
      LC_TIME = config.custom.extraLocale;
    };
    console.keyMap = config.custom.consoleKeyMap;

    programs.zsh.enable = true;
    users.defaultUserShell = pkgs.zsh;

    users.users.${config.custom.username} = {
      isNormalUser = true;
      shell = pkgs.zsh;
      initialPassword = lib.mkDefault config.custom.initialPassword;
      description = config.custom.userDescription;
      openssh.authorizedKeys.keys = config.custom.sshAuthorizedKeys;
      extraGroups = ["wheel"];
    };

    nixpkgs.config.allowUnfree = true;

    environment.systemPackages = with pkgs; [
      vim
      neovim
      wget
      curl
      git
      gh
      btop
      fastfetch
      ripgrep
      fd
      fzf
      unzip
      p7zip
      jq
      lsd
      lolcat
      gnupg
      pinentry-curses
      rbw
      bitwarden-cli
      self.packages.${pkgs.stdenv.hostPlatform.system}.bootstrap
      self.packages.${pkgs.stdenv.hostPlatform.system}.ninit
      self.packages.${pkgs.stdenv.hostPlatform.system}.nbox
      self.packages.${pkgs.stdenv.hostPlatform.system}.kssh
      self.packages.${pkgs.stdenv.hostPlatform.system}.ssh-vault
      self.packages.${pkgs.stdenv.hostPlatform.system}.deploy
      pciutils
      usbutils
      dnsutils
      mtr
      iperf3
      tcpdump
      ethtool
      iotop
      smartmontools
      lynis
      nvd
      sops
      age
    ];

    programs.ssh = {
      startAgent = true;
      extraConfig = ''
        Host *
          ForwardAgent no
          AddKeysToAgent 1h
      '';
    };
    systemd.user.settings.Manager.DefaultEnvironment = "SSH_AUTH_SOCK=%t/ssh-agent";
    systemd.user.services.ssh-agent.postStart = "${pkgs.systemd}/bin/systemctl --user set-environment SSH_AUTH_SOCK=%t/ssh-agent";

    services.openssh = {
      enable = lib.mkDefault true;
      settings = {
        PermitRootLogin = lib.mkDefault "no";
        PasswordAuthentication = lib.mkDefault false;
        KbdInteractiveAuthentication = lib.mkDefault false;
      };
    };

    security.sudo.execWheelOnly = true;

    services.resolved.settings.Resolve = {
      LLMNR = "false";
      MulticastDNS = "false";
      DNSOverTLS = "opportunistic";
    };

    boot.kernel.sysctl = {
      "kernel.kexec_load_disabled" = lib.mkDefault 1;
      "kernel.kptr_restrict" = 2;
      "fs.protected_fifos" = 2;
      "fs.protected_regular" = 2;
      "net.core.bpf_jit_harden" = 2;
      "dev.tty.ldisc_autoload" = 0;
      "net.ipv4.conf.all.accept_redirects" = 0;
      "net.ipv4.conf.default.accept_redirects" = 0;
      "net.ipv6.conf.all.accept_redirects" = 0;
      "net.ipv6.conf.default.accept_redirects" = 0;
      "net.ipv4.conf.all.send_redirects" = 0;
      "net.ipv4.conf.default.send_redirects" = 0;
      "net.ipv4.conf.all.accept_source_route" = 0;
      "net.ipv6.conf.all.accept_source_route" = 0;
      "net.ipv4.conf.all.log_martians" = 1;
      "net.ipv4.conf.default.log_martians" = 1;
    };

    boot.blacklistedKernelModules = ["dccp" "sctp" "rds" "tipc"];

    services.journald.settings.Journal = {
      SystemMaxUse = "500M";
    };

    systemd.coredump.settings.Coredump = {
      MaxUse = "200M";
      ProcessSizeMax = "1G";
    };

    system.activationScripts.diff = {
      supportsDryActivation = true;
      text = ''
        if [[ -e /run/current-system ]]; then
          echo "--- diff to current-system ---"
          ${pkgs.nvd}/bin/nvd --nix-bin-dir=${config.nix.package}/bin diff /run/current-system "$systemConfig"
          echo "--- end of diff ---"
        fi
      '';
    };

    programs.nix-ld = {
      enable = true;
      libraries = with pkgs; [
        stdenv.cc.cc
        zlib
        zstd
        xz
        bzip2
        openssl
        curl
        glib
        libxml2
        sqlite
        ncurses
        expat
        util-linux
      ];
    };

    services.envfs.enable = true;

    system.stateVersion = "26.05";
  };
}
