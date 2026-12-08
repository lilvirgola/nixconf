# Home Manager Configuration (`home/`)

Modular user-level dotfiles wired into NixOS via [nixos/features/core/home-manager.nix](../nixos/features/core/home-manager.nix) and [nixos/features/apps/vr.nix](../nixos/features/apps/vr.nix). Top-level files remain clean entrypoints while implementation details are split by concern.

```text
home/
├── core.nix                  # Entrypoint for all HM hosts (imports core/)
├── desktop.nix               # Entrypoint for graphical HM hosts (imports desktop/)
├── vr.nix                    # OpenVR (xrizer) & WayVR defaults
├── core/
│   ├── default.nix           # User identity, homeDirectory, stateVersion, HM self-manage
│   ├── cli.nix               # Fastfetch config, direnv, fzf, zoxide
│   ├── git.nix               # Git identity & defaults (from osConfig.custom.git)
│   └── zsh/
│       ├── default.nix       # Zsh options, oh-my-zsh, greeting, and script composition
│       ├── aliases.nix       # Shell aliases
│       ├── theme.nix         # AgnosterZak oh-my-zsh theme derivation
│       └── scripts/          # Standalone .zsh helpers (env, bw, pr-merge, fzf-tab, ssh)
└── desktop/
    ├── theme.nix             # GTK 3/4, dconf dark/light preference, Bibata cursor
    ├── apps.nix              # Zathura, Xfce helpers, Thunar custom actions, Kitty assets, session vars
    └── mime.nix              # XDG MIME default applications mapped from osConfig.custom.apps
```
