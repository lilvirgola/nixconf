{
  flake.nixosModules.gamingHardware = {
    pkgs,
    lib,
    ...
  }: let
    dualsenseUsbAudio = pkgs.writeShellApplication {
      name = "dualsense-usb-audio";
      runtimeInputs = with pkgs; [
        coreutils
        dualsensectl
        gawk
      ];
      text = ''
        sleep 0.5
        dev=$(dualsensectl -l | awk '/\(USB\)/ {print $1; exit}' || true)
        if [ -n "$dev" ]; then
          dualsensectl -d "$dev" speaker headphone
          dualsensectl -d "$dev" volume 200
          dualsensectl -d "$dev" microphone on
        else
          dualsensectl speaker headphone
          dualsensectl volume 200
          dualsensectl microphone on
        fi
      '';
    };
  in {
    hardware.steam-hardware.enable = true;

    services.udev = {
      packages = with pkgs; [
        game-devices-udev-rules
        dualsensectl
      ];
      extraRules = ''
        # Route DualSense / DualSense Edge 3.5mm headphone & mic automatically when attached via USB
        ACTION=="add", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="054c", ATTRS{idProduct}=="0ce6", TAG+="systemd", ENV{SYSTEMD_WANTS}+="dualsense-usb-audio.service"
        ACTION=="add", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="054c", ATTRS{idProduct}=="0df2", TAG+="systemd", ENV{SYSTEMD_WANTS}+="dualsense-usb-audio.service"
      '';
    };

    systemd.services.dualsense-usb-audio = {
      description = "Configure DualSense 3.5mm headphone and microphone routing over USB";
      serviceConfig = {
        Type = "oneshot";
        ExecStart = lib.getExe dualsenseUsbAudio;
      };
    };

    environment.systemPackages = with pkgs; [
      dualsensectl
    ];
  };
}
