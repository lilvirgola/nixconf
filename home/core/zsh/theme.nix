{
  stdenv,
  fetchFromGitHub,
}:
stdenv.mkDerivation {
  pname = "agnosterzak-zsh-theme";
  version = "unstable";
  src = fetchFromGitHub {
    owner = "zakaziko99";
    repo = "agnosterzak-ohmyzsh-theme";
    rev = "312f93f00b199d6c2506221f8366a7f216023100";
    hash = "sha256-N3xEJUztZwEt8ERV0Zn1G909Ncg/bIzeYYWOK67ks4o=";
  };
  dontBuild = true;
  installPhase = ''
    mkdir -p $out/share/oh-my-zsh/custom/themes
    cp agnosterzak.zsh-theme $out/share/oh-my-zsh/custom/themes/
  '';
}
