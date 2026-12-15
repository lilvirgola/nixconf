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
      automatic = lib.mkDefault true;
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
      download-buffer-size = 268435456; # 256 MiB
      builders-use-substitutes = true;
    };

    zramSwap = {
      enable = true;
      algorithm = "zstd";
      memoryPercent = 50;
      priority = 100;
    };

    services.earlyoom = {
      enable = true;
      freeMemThreshold = 5;
      freeSwapThreshold = 10;
    };

    boot.kernelModules = ["tcp_bbr"];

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
      btop
      ripgrep
      fd
      fzf
      unzip
      jq
      lsd
      self.packages.${pkgs.stdenv.hostPlatform.system}.bootstrap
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
        AllowUsers = lib.mkDefault [config.custom.username];
        X11Forwarding = lib.mkDefault false;
        AllowAgentForwarding = lib.mkDefault false;
        AllowTcpForwarding = lib.mkDefault "local";
        MaxAuthTries = lib.mkDefault 3;
        LoginGraceTime = lib.mkDefault 30;
        ClientAliveInterval = lib.mkDefault 300;
        ClientAliveCountMax = lib.mkDefault 2;
        UseDns = lib.mkDefault false;
      };
    };

    assertions = [
      {
        assertion =
          !(config.services.openssh.enable && !(config.services.openssh.settings.PasswordAuthentication or false))
          || (config.users.users.${config.custom.username}.openssh.authorizedKeys.keys != []);
        message = "SSH is enabled with PasswordAuthentication disabled, but no authorized SSH keys are configured for ${config.custom.username}.";
      }
    ];

    security.sudo = {
      execWheelOnly = true;
      extraConfig = ''
        Defaults timestamp_timeout=5
        Defaults passwd_tries=3
        Defaults lecture=never
      '';
    };

    services.resolved = {
      enable = lib.mkDefault true;
      settings.Resolve = {
        LLMNR = "false";
        MulticastDNS = "false";
        DNSOverTLS = "opportunistic";
      };
    };

    boot.kernel.sysctl = {
      # ZRAM-optimized VM & BBR networking performance
      "vm.swappiness" = lib.mkDefault 180;
      "vm.watermark_boost_factor" = 0;
      "vm.watermark_scale_factor" = 125;
      "vm.page-cluster" = 0;
      "net.core.default_qdisc" = "fq";
      "net.ipv4.tcp_congestion_control" = "bbr";

      # Kernel & network security hardening
      "kernel.kexec_load_disabled" = lib.mkDefault 1;
      "kernel.kptr_restrict" = 2;
      "kernel.dmesg_restrict" = 1;
      "kernel.unprivileged_bpf_disabled" = 1;
      "kernel.sysrq" = 176;
      "fs.protected_fifos" = 2;
      "fs.protected_regular" = 2;
      "fs.suid_dumpable" = 0;
      "net.core.bpf_jit_harden" = 2;
      "dev.tty.ldisc_autoload" = 0;
      "net.ipv4.tcp_syncookies" = 1;
      "net.ipv4.icmp_echo_ignore_broadcasts" = 1;
      "net.ipv4.icmp_ignore_bogus_error_responses" = 1;
      "net.ipv4.tcp_rfc1337" = 1;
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

    boot.blacklistedKernelModules = [
      "dccp"
      "sctp"
      "rds"
      "tipc"
      "appletalk"
      "ax25"
      "netrom"
      "rose"
      "atm"
      "cramfs"
      "freevxfs"
      "jffs2"
      "hfs"
      "hfsplus"
    ];

    services.journald.settings.Journal = {
      SystemMaxUse = "500M";
    };

    systemd.coredump = {
      enable = config.custom.enableCoredumps;
      settings.Coredump = lib.mkIf config.custom.enableCoredumps {
        MaxUse = "200M";
        ProcessSizeMax = "1G";
      };
    };

    systemd.settings.Manager = lib.mkIf (!config.custom.enableCoredumps) {
      DefaultLimitCORE = 0;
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

    system.stateVersion = "26.05";
  };
}
