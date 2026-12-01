{...}: let
  # Factory to build Antigravity packages against a given pkgs instance
  mkAntigravityPackages = pkgs: {
    ide = pkgs.antigravity-ide.overrideAttrs (old: {
      postInstall =
        (old.postInstall or "")
        + ''
          ln -sf antigravity-ide $out/bin/antigravity
        '';
    });

    cli = pkgs.antigravity-cli.overrideAttrs (old: {
      postInstall =
        (old.postInstall or "")
        + ''
          ln -sf agy $out/bin/antigravity-cli
        '';
    });
  };
in {
  perSystem = {pkgs, ...}: let
    packages = mkAntigravityPackages pkgs;
  in {
    packages = {
      antigravity-ide = packages.ide;
      antigravity-cli = packages.cli;
      agy = packages.cli;
    };
  };

  flake.nixosModules.antigravity = {
    config,
    pkgs,
    lib,
    ...
  }: let
    cfg = config.programs.antigravity;

    chosenIdePkg =
      if cfg.useFHS
      then pkgs.antigravity-ide.fhs
      else pkgs.antigravity-ide;
  in {
    options.programs.antigravity = {
      enable = lib.mkEnableOption "Antigravity AI Development Platform (IDE and CLI)";

      useFHS = lib.mkOption {
        type = lib.types.bool;
        default = false;
        description = ''
          Whether to run Antigravity IDE inside a Bubblewrap FHS sandbox.
          Defaults to false: running natively on the host with nix-ld and envfs,
          which allows SUID binaries like `sudo` to work in the integrated terminal
          without being blocked by PR_SET_NO_NEW_PRIVS.
        '';
      };

      enableSudo = lib.mkOption {
        type = lib.types.bool;
        default = true;
        description = ''
          Ensure the integrated terminal and environment allow sudo without sandbox privilege restrictions.
        '';
      };

      package = lib.mkOption {
        type = lib.types.package;
        default = chosenIdePkg;
        description = "Antigravity IDE package to install.";
      };

      cliPackage = lib.mkOption {
        type = lib.types.package;
        default = pkgs.antigravity-cli;
        description = "Antigravity CLI package to install.";
      };
    };

    config = lib.mkIf cfg.enable {
      assertions = [
        {
          assertion = cfg.enableSudo -> !cfg.useFHS;
          message = "Antigravity: `enableSudo = true` requires `useFHS = false` because Bubblewrap FHS sandboxing sets PR_SET_NO_NEW_PRIVS, preventing `sudo` from acquiring root privileges in the terminal.";
        }
      ];

      nixpkgs.overlays = [
        (_final: prev: let
          p = mkAntigravityPackages prev;
        in {
          antigravity-ide = p.ide;
          antigravity-ide-fhs = p.ide.fhs;
          antigravity-ide-fhsWithPackages = p.ide.fhsWithPackages;
          antigravity-cli = p.cli;
        })
      ];

      environment.systemPackages = [
        cfg.package
        cfg.cliPackage
      ];
    };
  };
}
