{
  perSystem = {
    pkgs,
    lib,
    ...
  }: let
    nixFileset = lib.fileset.fileFilter (f: f.hasExt "nix") ../.;
    nixSrc = lib.fileset.toSource {
      root = ../.;
      fileset = nixFileset;
    };
    nixLintSrc = lib.fileset.toSource {
      root = ../.;
      fileset = lib.fileset.unions [
        nixFileset
        ../statix.toml
      ];
    };
    pySrc = lib.fileset.toSource {
      root = ../.;
      fileset = lib.fileset.fileFilter (f: f.hasExt "py") ../packages;
    };
    shSrc = lib.fileset.toSource {
      root = ../.;
      fileset = lib.fileset.unions [
        ../bootstrap.sh
        ../.githooks/pre-commit
        ../.githooks/pre-push
        ../assets/pwn/pwninit-ghidra.sh
        (lib.fileset.fileFilter (f: f.hasExt "sh") ../packages)
      ];
    };
  in {
    formatter = pkgs.alejandra;

    devShells.default = pkgs.mkShell {
      packages = with pkgs; [
        alejandra
        statix
        deadnix
        nixd
        ruff
        shellcheck
      ];

      shellHook = ''
        if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
          git config core.hooksPath .githooks
        fi
      '';
    };

    checks = {
      nix-fmt =
        pkgs.runCommand "nix-fmt-check" {
          nativeBuildInputs = [pkgs.alejandra];
        } ''
          if ! alejandra --check ${nixSrc} 2>&1; then
            echo
            echo "Nix files are not alejandra-clean. Fix with: nix fmt"
            exit 1
          fi
          touch $out
        '';

      nix-lint =
        pkgs.runCommand "nix-lint-check" {
          nativeBuildInputs = [pkgs.statix pkgs.deadnix];
        } ''
          statix check -c ${nixLintSrc}/statix.toml ${nixLintSrc}
          deadnix --fail ${nixLintSrc}
          touch $out
        '';

      python-lint =
        pkgs.runCommand "python-lint-check" {
          nativeBuildInputs = [pkgs.ruff];
        } ''
          ruff check --cache-dir=/tmp/ruff-cache ${pySrc}/packages
          touch $out
        '';

      shell-lint =
        pkgs.runCommand "shell-lint-check" {
          nativeBuildInputs = [pkgs.shellcheck pkgs.findutils];
        } ''
          shellcheck --severity=warning \
            ${shSrc}/bootstrap.sh \
            ${shSrc}/.githooks/pre-commit \
            ${shSrc}/.githooks/pre-push \
            ${shSrc}/assets/pwn/pwninit-ghidra.sh
          find ${shSrc}/packages -name '*.sh' -exec shellcheck --severity=warning {} +
          touch $out
        '';
    };
  };
}
