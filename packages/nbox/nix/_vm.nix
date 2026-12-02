{
  flakeDir,
  system ? builtins.currentSystem,
  target ? "devShell",
  memorySize ? 2048,
  cores ? 2,
  isolated ? false,
  forwardPortsJson ? "[]",
}: let
  projectFlake = builtins.getFlake ("path:" + flakeDir);
  nixpkgs = projectFlake.inputs.nixpkgs or (builtins.getFlake "nixpkgs");
  pkgs = nixpkgs.legacyPackages.${system};
  inherit (pkgs) lib;

  devShell =
    projectFlake.devShells.${system}.default
    or (throw "Flake at '${flakeDir}' does not define devShells.${system}.default");

  shellPackages = lib.filter lib.isDerivation (
    (devShell.nativeBuildInputs or [])
    ++ (devShell.buildInputs or [])
    ++ (devShell.propagatedBuildInputs or [])
    ++ (devShell.propagatedNativeBuildInputs or [])
  );

  packageTarget =
    projectFlake.packages.${system}.default
    or (throw "Flake at '${flakeDir}' does not define packages.${system}.default");

  selectedPkgs =
    if target == "package"
    then [packageTarget]
    else if target == "devShell"
    then shellPackages
    else throw "Unsupported nbox VM target '${target}' (expected 'devShell' or 'package')";

  forwardPorts = builtins.fromJSON forwardPortsJson;

  vmSystem = nixpkgs.lib.nixosSystem {
    inherit system;
    modules = [
      (nixpkgs + "/nixos/modules/virtualisation/qemu-vm.nix")
      ({
        pkgs,
        lib,
        ...
      }: {
        networking.hostName = "nbox-vm";
        nixpkgs.hostPlatform = system;

        virtualisation = {
          graphics = false;
          inherit memorySize cores;
          forwardPorts = lib.optionals (!isolated) forwardPorts;
          sharedDirectories.workspace = {
            source = flakeDir;
            target = "/workspace";
          };
          qemu.networkingOptions = lib.mkIf isolated (lib.mkForce ["-nic" "none"]);
        };

        fileSystems."/workspace".options = lib.mkIf isolated (lib.mkAfter ["ro"]);

        users.users.dev = {
          isNormalUser = true;
          extraGroups = lib.optionals (!isolated) ["wheel"];
          password = "";
        };

        security.sudo.wheelNeedsPassword = lib.mkIf (!isolated) false;
        services.getty.autologinUser = "dev";

        environment.systemPackages =
          selectedPkgs
          ++ (with pkgs; [
            git
            coreutils
            vim
            curl
          ]);

        environment.interactiveShellInit = ''
          if [ -d /workspace ]; then
            cd /workspace || true
          fi
        '';

        system.stateVersion = "26.05";
      })
    ];
  };
in
  vmSystem.config.system.build.vm
