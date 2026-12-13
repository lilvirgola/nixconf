{
  pkgs,
  lib,
  osConfig,
  ...
}: let
  agnosterzak = pkgs.callPackage ./theme.nix {};
  fastfetchConfig = ../../../assets/fastfetch/config-compact-no-source.jsonc;
  asciiCatsDir = ../../../assets/ascii-cats;
in {
  imports = [
    ./aliases.nix
  ];

  home.packages = with pkgs; [
    zsh-completions
  ];

  programs.zsh = {
    enable = true;
    enableCompletion = true;
    sessionVariables = lib.optionalAttrs ((osConfig.programs.nh.enable or false) && (osConfig.programs.nh.flake or null) != null) {
      NH_FLAKE = osConfig.programs.nh.flake;
    };
    completionInit = ''
      autoload -Uz compinit
      if [[ -n ''${ZDOTDIR:-$HOME}/.zcompdump(#qN.mh+24) ]]; then
        compinit
      else
        compinit -C
      fi
    '';
    autosuggestion.enable = true;
    syntaxHighlighting.enable = true;

    history = {
      size = 10000;
      path = "$HOME/.zsh_history";
      ignoreDups = true;
      share = true;
      append = true;
    };

    oh-my-zsh = {
      enable = true;
      theme = "agnosterzak";
      custom = "${agnosterzak}/share/oh-my-zsh/custom";
      plugins = [
        "git"
        "sudo"
        "extract"
        "colored-man-pages"
        "systemd"
      ];
    };

    initContent = lib.concatStringsSep "\n\n" [
      (builtins.readFile ./scripts/env.zsh)
      (builtins.readFile ./scripts/bw.zsh)
      (builtins.readFile ./scripts/pr-merge.zsh)
      ''
        # Fastfetch with random ascii-cat logo piped to lolcat (top-level interactive terminals only)
        if [[ -o interactive && -t 1 && -z "''${VSCODE_INJECTION:-}" && -z "''${ANTIGRAVITY_AGENT:-}" && "$SHLVL" -eq 1 ]] && command -v fastfetch >/dev/null 2>&1; then
          FASTFETCH_CONFIG="${fastfetchConfig}"
          CAT_DIR="$HOME/ascii-cats"
          if [ ! -d "$CAT_DIR" ] || ! ls "$CAT_DIR"/*.txt >/dev/null 2>&1; then
            CAT_DIR="${asciiCatsDir}"
          fi

          if ls "$CAT_DIR"/*.txt >/dev/null 2>&1; then
            RANDOM_CAT=$(ls "$CAT_DIR"/*.txt 2>/dev/null | shuf -n 1)
            LOGO_ARG=(--logo "$RANDOM_CAT" --logo-padding 7)
          else
            LOGO_ARG=()
          fi

          if command -v lolcat >/dev/null 2>&1; then
            fastfetch -c "$FASTFETCH_CONFIG" "''${LOGO_ARG[@]}" 2>/dev/null | lolcat
          else
            fastfetch -c "$FASTFETCH_CONFIG" "''${LOGO_ARG[@]}" 2>/dev/null
          fi
        fi
      ''
      "source ${pkgs.zsh-fzf-tab}/share/fzf-tab/fzf-tab.plugin.zsh"
      (builtins.readFile ./scripts/fzf-tab.zsh)
      (builtins.readFile ./scripts/ssh.zsh)
    ];
  };
}
