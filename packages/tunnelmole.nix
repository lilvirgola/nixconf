{...}: {
  perSystem = {pkgs, ...}: {
    packages.tunnelmole = pkgs.stdenv.mkDerivation {
      pname = "tunnelmole";
      version = "2.4.3";
      src = pkgs.fetchurl {
        url = "https://tunnelmole.com/downloads/tmole-linux.gz";
        hash = "sha256-qcGoEpA20Ms2CbF3tD4wbdI5AH9jkSCJzowwruHYAU4=";
      };
      nativeBuildInputs = [pkgs.gzip];
      dontUnpack = true;
      dontPatchELF = true;
      dontStrip = true;
      installPhase = ''
        mkdir -p $out/bin
        gzip -dc $src > $out/bin/tmole
        chmod +x $out/bin/tmole
        ln -s $out/bin/tmole $out/bin/tunnelmole
      '';
    };
  };
}
