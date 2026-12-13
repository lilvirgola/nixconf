{
  lib,
  osConfig,
  ...
}: let
  hasNh = osConfig.programs.nh.enable or false;
  hasWm = (osConfig.programs.mango.enable or false) || (osConfig.programs.niri.enable or false);
  hasOllama = osConfig.services.ollama.enable or false;
  hasAntigravity = osConfig.programs.antigravity.enable or false;
  hasSecurity = osConfig.programs.wireshark.enable or false;
  hasNetworkManager = osConfig.networking.networkmanager.enable or false;
in {
  programs.zsh.shellAliases =
    {
      ls = "lsd";
      l = "ls -l";
      la = "ls -a";
      lla = "ls -la";
      lt = "ls --tree";
      py = "python";
      pip = "pip3";
    }
    // (
      if hasNh
      then {
        rebuild = "nh os switch";
        nrs = "nh os switch";
        nrt = "nh os test";
        nrb = "nh os boot";
        nru = "nh os switch --update";
      }
      else {
        rebuild = ''sudo nixos-rebuild switch --flake "$HOME/nixconf#$(hostname)"'';
        nrs = ''sudo nixos-rebuild switch --flake "$HOME/nixconf#$(hostname)"'';
        nrt = ''sudo nixos-rebuild test --flake "$HOME/nixconf#$(hostname)"'';
        nrb = ''sudo nixos-rebuild boot --flake "$HOME/nixconf#$(hostname)"'';
      }
    )
    // lib.optionalAttrs hasNh {
      nix-template = "ninit";
      ssh-vault-save = "ssh-vault-add";
      ssh-vault-push = "ssh-vault-add";
      ssh-vault-ls = "ssh-vault-list";
      bwu = "bw unlock";
      bwl = "bw lock";
      rbwu = "rbw unlock";
      rbwl = "rbw lock";
    }
    // lib.optionalAttrs hasWm {
      keys = "keyhints";
    }
    // lib.optionalAttrs hasSecurity {
      pwninit = "pwninit-ghidra";
    }
    // lib.optionalAttrs hasAntigravity {
      antigravity = "antigravity-ide";
    }
    // lib.optionalAttrs hasNetworkManager {
      openfortivpn = "sudo openfortivpn";
    }
    // lib.optionalAttrs hasOllama {
      ollama-up = "sudo systemctl start ollama && echo '✓ Ollama CUDA daemon online (http://localhost:11434)'";
      ollama-down = "sudo systemctl stop ollama && echo '✓ Ollama daemon stopped (VRAM released)'";
      ollama-stat = "systemctl status ollama";
    };
}
