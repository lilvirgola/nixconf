{...}: {
  perSystem = {pkgs, ...}: let
    runtimeInputs = with pkgs; [
      coreutils
      gnugrep
      jq
      openssh
      rbw
      bitwarden-cli
    ];

    sshVaultLoad = pkgs.writeShellApplication {
      name = "ssh-vault-load";
      inherit runtimeInputs;
      text = builtins.readFile ./ssh-vault-load.sh;
    };

    sshVaultList = pkgs.writeShellApplication {
      name = "ssh-vault-list";
      inherit runtimeInputs;
      text = builtins.readFile ./ssh-vault-list.sh;
    };

    sshVaultAdd = pkgs.writeShellApplication {
      name = "ssh-vault-add";
      inherit runtimeInputs;
      text = builtins.readFile ./ssh-vault-add.sh;
    };
  in {
    packages.ssh-vault = pkgs.symlinkJoin {
      name = "ssh-vault";
      paths = [sshVaultLoad sshVaultList sshVaultAdd];
    };
  };
}
