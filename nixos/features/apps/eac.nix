{inputs, ...}: {
  flake.nixosModules.eac = {
    config,
    lib,
    pkgs,
    ...
  }: let
    hasNvidia = lib.elem "nvidia" config.services.xserver.videoDrivers;
    eacRebootRoot = pkgs.writeShellApplication {
      name = "eac-reboot-root";
      runtimeInputs = [config.systemd.package];
      text = ''
        ${lib.getExe config.system.build.eacnix.eacnix-boot} next --label ${lib.escapeShellArg config.eacnix.boot.label}
        exec systemctl reboot
      '';
    };
    eacToggleReboot = pkgs.writeShellApplication {
      name = "eac-toggle-reboot";
      runtimeInputs = [
        pkgs.gnugrep
        config.systemd.package
      ];
      text = ''
        if grep -qw 'lockdown=integrity' /proc/cmdline; then
          exec systemctl reboot
        else
          exec /run/wrappers/bin/sudo -n ${lib.getExe eacRebootRoot}
        fi
      '';
    };
  in {
    imports = [
      inputs.eacnix.nixosModules.default
    ];

    eacnix = {
      enable = true;
      mode = "specialisation";
      vendor = lib.mkDefault (
        if hasNvidia
        then "bazzite"
        else "fedora"
      );
      nvidia.enable = lib.mkDefault hasNvidia;
      boot = {
        addToBootOrder = true;
        generations = 3;
      };
    };

    environment.systemPackages = [
      eacToggleReboot
    ];

    # Register `org.freedesktop.portal.Flatpak` (`flatpak-portal`) on the real host so
    # EAC Linux v2 inside Steam Runtime (`pressure-vessel` / `umu-run`) containers can
    # invoke host-side service installation instead of failing with error 209.
    services.flatpak.enable = true;

    # Allow wheel users to trigger one-shot `eacnix-boot next` without a password prompt
    # from the Noctalia session menu while leaving all other sudo commands authenticated.
    security.sudo.extraRules = [
      {
        groups = ["wheel"];
        commands = [
          {
            command = lib.getExe eacRebootRoot;
            options = ["NOPASSWD"];
          }
        ];
      }
    ];

    # Allow EAC Linux v2 to install its systemd service and helper binary
    # on the compliant `eac` specialisation (nix-ld is already enabled in core),
    # and pass `sysctl.kernel.kexec_load_disabled=1` on the measured kernel cmdline
    # rather than relying solely on `/etc/sysctl.d`.
    # Pre-built vendor kernels lack `.dev` headers required to build opensnitch-ebpf,
    # and disabling OpenSnitch on the EAC specialisation also avoids interfering with
    # EAC's outbound attestation traffic (daily NixOS keeps OpenSnitch enabled).
    specialisation.eac.configuration = {
      boot.kernelParams = [
        "sysctl.kernel.kexec_load_disabled=1"
      ];
      services.opensnitch.enable = lib.mkForce false;
      systemd.tmpfiles.rules = [
        "d /usr/lib/systemd/system 0755 root root -"
        "d /usr/local/bin 0755 root root -"
      ];
    };
  };
}
