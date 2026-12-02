"""Fast isolated devShell/command sandbox using bubblewrap or rootless Podman."""

import os
import shlex
import shutil
import subprocess

from nbox.container import run_container
from nbox.ui import fail, info


def build_bwrap_args(
    flake_dir: str,
    inner_cmd: list[str],
    net_none: bool = False,
    readonly: bool = False,
) -> list[str]:
    """Build bubblewrap arguments that isolate the workspace and drop privileges."""
    bind_flag = "--ro-bind" if readonly else "--bind"
    args = [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--cap-drop",
        "ALL",
        "--new-session",
        "--ro-bind",
        "/nix/store",
        "/nix/store",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        "/home/sandbox",
        "--setenv",
        "HOME",
        "/home/sandbox",
        "--setenv",
        "TERM",
        os.environ.get("TERM", "xterm-256color"),
        bind_flag,
        flake_dir,
        "/workspace",
        "--chdir",
        "/workspace",
    ]

    for sys_path in ("/etc/ssl", "/etc/static/ssl", "/bin", "/usr/bin"):
        if os.path.exists(sys_path):
            args.extend(["--ro-bind", sys_path, sys_path])

    if net_none:
        args.append("--unshare-net")
    else:
        for net_file in ("/etc/resolv.conf", "/etc/hosts", "/etc/nsswitch.conf"):
            if os.path.exists(net_file):
                args.extend(["--ro-bind", net_file, net_file])

    args.extend(inner_cmd)
    return args


def run_sandbox(
    flake_dir: str,
    backend: str = "bwrap",
    net_none: bool = False,
    readonly: bool = False,
    cmd: list[str] | None = None,
) -> None:
    """Execute a command (or interactive shell) inside an isolated flake sandbox."""
    if backend == "podman":
        run_container(
            flake_dir,
            target="devShell",
            build=True,
            readonly=readonly,
            net_none=net_none,
            extra_cmd=cmd,
        )
        return

    if not shutil.which("bwrap"):
        fail("'bwrap' (bubblewrap) was not found on PATH.")

    info("Evaluating flake dev environment for bubblewrap sandbox...")
    env_proc = subprocess.run(
        ["nix", "print-dev-env", "--no-write-lock-file", flake_dir],
        check=False,
        capture_output=True,
        text=True,
    )
    if env_proc.returncode != 0:
        fail(f"Failed to evaluate devShell:\n{env_proc.stderr.strip()}", env_proc.returncode)

    target_cmd = cmd if cmd else ["bash"]
    quoted_cmd = " ".join(shlex.quote(arg) for arg in target_cmd)
    bootstrap_script = f"eval {shlex.quote(env_proc.stdout)}\nexec {quoted_cmd}"

    bwrap_args = build_bwrap_args(
        flake_dir,
        ["/bin/sh", "-c", bootstrap_script],
        net_none=net_none,
        readonly=readonly,
    )

    net_note = "no-net" if net_none else "net"
    fs_note = "ro" if readonly else "rw"
    info(f"Entering bwrap sandbox ({net_note}, {fs_note} /workspace, caps dropped)...")
    proc = subprocess.run(bwrap_args, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
