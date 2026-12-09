{
  flake.nixosModules.emulation = {pkgs, ...}: {
    environment.systemPackages = with pkgs; [
      # Standalone emulators (PS2 & Nintendo DS)
      pcsx2
      melonds

      # RetroArch with classic console cores (GBA, SNES, PS1, NES, Genesis/MD, N64)
      (retroarch.withCores (cores:
        with cores; [
          mgba
          snes9x
          swanstation
          mesen
          genesis-plus-gx
          mupen64plus
        ]))

      # ROM utilities (chdman for lossless PS2/PS1 ISO -> CHD compression)
      mame-tools
    ];
  };
}
