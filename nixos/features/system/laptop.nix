{
  flake.nixosModules.laptopFeatures = {
    config,
    pkgs,
    lib,
    ...
  }: let
    hibernateDelaySec = 3600;
    hibernateSettleSec = 10;
    suspendThenHibernateScript = pkgs.writeShellApplication {
      name = "suspend-then-hibernate-with-settle";
      runtimeInputs = with pkgs; [
        coreutils
        util-linux
      ];
      text = ''
        delay="''${HIBERNATE_DELAY_SEC:-${toString hibernateDelaySec}}"
        settle="${toString hibernateSettleSec}"
        systemd_sleep="${config.systemd.package}/lib/systemd/systemd-sleep"
        lid_file="/proc/acpi/button/lid/LID0/state"

        read_lid_state() {
          if [ -r "$lid_file" ]; then
            cat "$lid_file"
          else
            echo ""
          fi
        }

        lid_before="$(read_lid_state)"
        target_epoch=$(($(date +%s) + delay))

        cleanup() {
          rtcwake -m disable >/dev/null 2>&1 || true
        }
        trap cleanup EXIT

        cleanup
        rtcwake -m no -s "$delay"

        "$systemd_sleep" suspend
        cleanup

        now_epoch="$(date +%s)"
        # Only hibernate if woken at/after the RTC alarm (5s jitter tolerance)
        if [ "$now_epoch" -lt $((target_epoch - 5)) ]; then
          exit 0
        fi

        # Let ACPI EC, GPU, and USB Bluetooth firmware settle after S3 wake before entering S4
        sleep "$settle"

        # Abort hibernation if the user opened the lid during the settle window
        lid_after="$(read_lid_state)"
        if [[ "$lid_before" == *closed* && "$lid_after" == *open* ]]; then
          exit 0
        fi

        exec "$systemd_sleep" hibernate
      '';
    };
  in {
    hardware.enableRedistributableFirmware = true;
    hardware.cpu.amd.updateMicrocode = true;

    # Avoid freezing user sessions during sleep so FUSE daemons don't deadlock hibernation,
    # and add a 10s settling delay between S3 wake and S4 hibernate (Acer A715-42G hangs
    # on an immediate S3 -> S4 transition).
    systemd.services =
      lib.genAttrs [
        "systemd-hibernate"
        "systemd-hybrid-sleep"
      ] (_: {
        environment.SYSTEMD_SLEEP_FREEZE_USER_SESSIONS = "false";
      })
      // lib.genAttrs [
        "systemd-suspend"
        "systemd-suspend-then-hibernate"
      ] (_: {
        environment.SYSTEMD_SLEEP_FREEZE_USER_SESSIONS = "false";
        serviceConfig.ExecStart = [
          ""
          (lib.getExe suspendThenHibernateScript)
        ];
      });

    # Bluetooth & Blueman manager
    hardware.bluetooth = {
      enable = true;
      powerOnBoot = true;
    };
    services.blueman.enable = true;

    # ELAN Fingerprint reader (04f3:0c4f)
    services.fprintd.enable = true;

    # Logitech Bolt / Unifying wireless receiver daemon & GUI (Solaar)
    hardware.logitech.wireless.enable = true;
    programs.solaar.enable = true;

    # Filesystem drivers: Btrfs and NTFS (for external drives)
    boot.supportedFilesystems = ["btrfs" "ntfs"];

    # MediaTek MT7921 Wi-Fi: disable PCIe ASPM for resume stability
    boot.extraModprobeConfig = ''
      options mt7921e disable_aspm=1
    '';

    # Power management & Lid switch
    services.logind.settings.Login = {
      HandleLidSwitch = "suspend-then-hibernate";
      HandleLidSwitchDocked = "ignore";
    };

    environment.systemPackages = with pkgs; [
      acpi
    ];
  };
}
