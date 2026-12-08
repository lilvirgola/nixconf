{
  programs.zsh.shellAliases = {
    ls = "lsd";
    l = "ls -l";
    la = "ls -a";
    lla = "ls -la";
    lt = "ls --tree";
    py = "python";
    pip = "pip3";
    ghidra-auto = "ghidra-auto";
    pwninit = "pwninit-ghidra";
    antigravity = "antigravity-ide";
    agy = "agy";
    ninit = "ninit";
    nix-template = "ninit";
    keyhints = "keyhints";
    keys = "keyhints";
    openfortivpn = "sudo openfortivpn";
    ollama-up = "sudo systemctl start ollama && echo '✓ Ollama CUDA daemon online (http://localhost:11434)'";
    ollama-down = "sudo systemctl stop ollama && echo '✓ Ollama daemon stopped (VRAM released)'";
    ollama-stat = "systemctl status ollama";
    ssh-vault-save = "ssh-vault-add";
    ssh-vault-push = "ssh-vault-add";
    ssh-vault-ls = "ssh-vault-list";
    bwu = "bw unlock";
    bwl = "bw lock";
    rbwu = "rbw unlock";
    rbwl = "rbw lock";
  };
}
