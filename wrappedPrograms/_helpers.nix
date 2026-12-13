# Shared compositor helper derivations reused across MangoWM, Niri, and keyhints
{
  pkgs,
  lib,
}: let
  grim = lib.getExe pkgs.grim;
  slurp = lib.getExe pkgs.slurp;
  swappy = lib.getExe pkgs.swappy;
in {
  screenshotSwappy = pkgs.writeShellScript "screenshot-swappy" ''
    ${grim} -g "$(${slurp})" - | ${swappy} -f -
  '';

  screenshotFull = pkgs.writeShellScript "screenshot-full" ''
    mkdir -p "$HOME/Pictures/Screenshots"
    ${grim} "$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png"
  '';

  screenshotArea = pkgs.writeShellScript "screenshot-area" ''
    mkdir -p "$HOME/Pictures/Screenshots"
    ${grim} -g "$(${slurp})" "$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png"
  '';
}
