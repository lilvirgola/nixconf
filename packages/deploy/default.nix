{...}: {
  perSystem = {pkgs, ...}: {
    packages.deploy = pkgs.writeShellApplication {
      name = "deploy";
      runtimeInputs = with pkgs; [
        nixos-rebuild
        openssh
        coreutils
      ];
      text = builtins.readFile ./deploy.sh;
    };
  };
}
