"""System inspection, flake validation, password setup, and NixOS install/switch."""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import questionary

from nixconf_bootstrap.ui import CUSTOM_STYLE, error, info, success, warn


def is_mountpoint(path: Path) -> bool:
    """Return True if path is currently mounted."""
    if not path.is_dir():
        return False
    if shutil.which("mountpoint"):
        proc = subprocess.run(
            ["mountpoint", "-q", str(path)],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if proc.returncode == 0:
            return True
    return os.path.ismount(path)


def detect_live_installer(
    current_system: Path = Path("/run/current-system"),
    mnt_path: Path = Path("/mnt"),
) -> bool:
    """Return True when running from a NixOS live ISO with target mounted at /mnt."""
    return not current_system.exists() and is_mountpoint(mnt_path)


def detect_active_specialisation(
    host_modules: list[str] | None = None,
    cmdline_path: Path = Path("/proc/cmdline"),
) -> str | None:
    """Return the active specialisation name if booted into one (e.g. eac)."""
    if not cmdline_path.is_file():
        return None
    try:
        tokens = cmdline_path.read_text(encoding="utf-8", errors="ignore").split()
    except OSError:
        return None
    if "lockdown=integrity" in tokens and (host_modules is None or "eac" in host_modules):
        return "eac"
    return None


def resolve_target_user(repo_dir: Path, host_name: str, default: str = "virgola") -> str:
    """Resolve custom.username from the host configuration, falling back safely."""
    if not shutil.which("nix"):
        return default
    proc = subprocess.run(
        [
            "nix",
            "eval",
            "--raw",
            f"{repo_dir}#nixosConfigurations.{host_name}.config.custom.username",
            "--extra-experimental-features",
            "nix-command flakes",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return default


def validate_flake(repo_dir: Path, host_name: str, *, format_paths: list[Path] | None = None) -> None:
    """Optionally format bootstrap-managed Nix files and evaluate the host toplevel."""
    if not shutil.which("nix"):
        warn("Nix binary not found in PATH. Skipping pre-build validation.")
        return

    if format_paths:
        nix_paths = [str(p) for p in format_paths if p.suffix == ".nix" and p.exists()]
        if nix_paths:
            fmt_proc = subprocess.run(
                ["nix", "fmt", *nix_paths],
                cwd=str(repo_dir),
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if fmt_proc.returncode == 0:
                info("Formatted generated Nix files with flake formatter.")

    info(f"Evaluating system toplevel derivation for [bold]{host_name}[/bold]...")
    proc = subprocess.run(
        [
            "nix",
            "eval",
            f"{repo_dir}#nixosConfigurations.{host_name}.config.system.build.toplevel.drvPath",
            "--extra-experimental-features",
            "nix-command flakes",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        error("Flake evaluation failed:")
        if proc.stderr.strip():
            print(proc.stderr.strip(), file=sys.stderr)
        sys.exit(proc.returncode or 1)
    success("Flake evaluation succeeded with 0 errors!")


def configure_password(repo_dir: Path, host_name: str) -> None:
    """Prompt to update the target user's local password if the account already exists."""
    target_user = resolve_target_user(repo_dir, host_name)
    try:
        update = questionary.confirm(
            f"Would you like to set/update the password for user '{target_user}'?",
            default=False,
            style=CUSTOM_STYLE,
        ).ask()
    except KeyboardInterrupt:
        return

    if not update:
        return

    id_proc = subprocess.run(
        ["id", target_user],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if id_proc.returncode == 0:
        info(f"Updating password for existing user '{target_user}'...")
        pw_proc = subprocess.run(["sudo", "passwd", target_user], check=False)
        if pw_proc.returncode == 0:
            success(f"Password updated for '{target_user}'!")
        else:
            warn(f"Password update exited with status {pw_proc.returncode}.")
    else:
        info(f"User '{target_user}' will be created during the system rebuild.")
        info(f"Set password after first boot with: sudo passwd {target_user}")


def build_apply_command(
    repo_dir: Path,
    host_name: str,
    *,
    is_live: bool,
    specialisation: str | None = None,
) -> list[str]:
    """Build the sudo nixos-install or nixos-rebuild command list."""
    flake_target = f"{repo_dir}#{host_name}"
    if is_live:
        return ["sudo", "nixos-install", "--flake", flake_target]

    cmd = ["sudo", "nixos-rebuild", "switch", "--flake", flake_target]
    if specialisation:
        cmd.extend(["--specialisation", specialisation])
    return cmd


def apply_configuration(
    repo_dir: Path,
    host_name: str,
    *,
    is_live: bool,
    specialisation: str | None = None,
    dry_run: bool = False,
    assume_yes: bool = False,
) -> None:
    """Apply (or print during dry-run) the NixOS install/switch command."""
    cmd = build_apply_command(
        repo_dir,
        host_name,
        is_live=is_live,
        specialisation=specialisation,
    )
    cmd_str = shlex.join(cmd)

    if dry_run:
        success("Dry-run complete! System configuration evaluated cleanly.")
        info("To apply this configuration, run:")
        print(f"  {cmd_str}")
        return

    prompt_msg = (
        f"Live installer detected. Run '{cmd_str}'?"
        if is_live
        else f"Apply configuration now with '{cmd_str}'?"
    )
    if not assume_yes:
        try:
            proceed = questionary.confirm(prompt_msg, default=True, style=CUSTOM_STYLE).ask()
        except KeyboardInterrupt:
            return
        if not proceed:
            info("Skipped apply. You can manually apply anytime with:")
            print(f"  {cmd_str}")
            return

    info(f"Running: {cmd_str}")
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        error(f"Apply command failed with exit code {proc.returncode}.")
        sys.exit(proc.returncode)

    if is_live:
        success("Installation complete! You may now reboot into your new system.")
    else:
        success(f"System successfully switched to #{host_name}!")
