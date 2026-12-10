{
  lib,
  osConfig,
  ...
}: let
  inherit (osConfig.custom) apps;
  mkMime = desktop: types: lib.genAttrs types (_: [desktop]);
in {
  xdg.mimeApps = {
    enable = true;
    defaultApplications =
      mkMime apps.browserDesktop [
        "text/html"
        "application/xhtml+xml"
        "x-scheme-handler/http"
        "x-scheme-handler/https"
        "x-scheme-handler/about"
        "x-scheme-handler/unknown"
      ]
      // mkMime apps.fileManagerDesktop [
        "inode/directory"
      ]
      // mkMime apps.pdfViewerDesktop [
        "application/pdf"
        "application/x-pdf"
      ]
      // mkMime "org.pwmt.zathura.desktop" [
        "application/postscript"
        "image/vnd.djvu"
      ]
      // mkMime apps.imageViewerDesktop [
        "image/png"
        "image/jpeg"
        "image/webp"
        "image/gif"
        "image/bmp"
        "image/tiff"
        "image/svg+xml"
      ]
      // mkMime apps.mediaPlayerDesktop [
        "video/mp4"
        "video/x-matroska"
        "video/webm"
        "video/quicktime"
        "video/x-msvideo"
        "audio/mpeg"
        "audio/flac"
        "audio/ogg"
        "audio/wav"
        "audio/mp4"
        "audio/x-opus+ogg"
      ]
      // mkMime apps.editorDesktop [
        "text/plain"
        "text/markdown"
        "text/x-python"
        "text/x-csrc"
        "text/x-c++src"
        "text/x-shellscript"
        "application/json"
        "application/x-yaml"
        "application/toml"
        "application/xml"
      ]
      // mkMime apps.calendarDesktop [
        "text/calendar"
      ];
  };
}
