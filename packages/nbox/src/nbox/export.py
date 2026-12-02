"""Portable bundle exporter (`nbox export`)."""

import os
import shutil
import subprocess
import tarfile
import tempfile

from nbox.container import build_oci_image
from nbox.flake import current_system, sanitize_name
from nbox.ui import fail, info, success


def export_bundle(
    flake_dir: str,
    fmt: str = "oci",
    target: str = "devShell",
    name: str | None = None,
    tag: str = "latest",
    out_path: str | None = None,
) -> str:
    """Export a self-contained OCI tarball or built package archive ready for remote transfer."""
    app_name = sanitize_name(name or os.path.basename(os.path.abspath(flake_dir)))

    if fmt == "oci":
        _, store_tarball = build_oci_image(
            flake_dir,
            target=target,
            name=app_name,
            tag=tag,
            load=False,
        )
        dest = os.path.abspath(out_path or os.path.join(flake_dir, f"{app_name}-{tag}.oci.tar.gz"))
        shutil.copyfile(store_tarball, dest)
        success(f"Exported OCI tarball: [bold green]{dest}[/bold green]")
        info(f"Load on remote host: podman load -i {os.path.basename(dest)}")
        return dest

    if fmt == "package":
        system = current_system()
        dest = os.path.abspath(out_path or os.path.join(flake_dir, f"{app_name}-{system}.tar.gz"))
        info(f"Building flake package .#packages.{system}.default...")
        with tempfile.TemporaryDirectory(prefix="nbox-export-") as tmpdir:
            out_link = os.path.join(tmpdir, "pkg")
            proc = subprocess.run(
                ["nix", "build", f"{flake_dir}#default", "--out-link", out_link],
                check=False,
            )
            if proc.returncode != 0:
                fail("Failed to build flake default package.", proc.returncode)
            real_out = os.path.realpath(out_link)
            with tarfile.open(dest, "w:gz") as tar:
                tar.add(real_out, arcname=app_name)
        success(f"Exported package archive: [bold green]{dest}[/bold green]")
        return dest

    fail(f"Unsupported export format '{fmt}' (expected 'oci' or 'package').")
    return ""
