"""Disko inspection, lsblk device display, and confirmed partitioning."""

import subprocess
import sys

import questionary

from nixconf_bootstrap.hosts import HostInfo
from nixconf_bootstrap.ui import CUSTOM_STYLE, console, error, info, success, warn


def list_block_devices() -> str:
    """Return formatted lsblk output for non-partition block devices."""
    proc = subprocess.run(
        ["lsblk", "-d", "-o", "NAME,SIZE,MODEL,TRAN,TYPE"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def list_disk_choices() -> list[tuple[str, str]]:
    """Return (device_path, label) pairs for physical disks detected via lsblk."""
    proc = subprocess.run(
        ["lsblk", "-dn", "-o", "PATH,SIZE,MODEL,TYPE"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []

    choices: list[tuple[str, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 2:
            continue
        path = parts[0]
        if parts[-1] != "disk":
            continue
        size = parts[1]
        model = parts[2] if len(parts) >= 4 else ""
        label = f"{path} ({size}" + (f", {model}" if model else "") + ")"
        choices.append((path, label))
    return choices


def run_disko(host: HostInfo, *, assume_yes: bool = False) -> None:
    """Display target disk info, require typed confirmation, and run disko."""
    disko_path = host.path / "_disko.nix"
    if not disko_path.is_file():
        error(f"No _disko.nix found at {disko_path}!")
        sys.exit(1)

    target_device = host.disko_device or "unknown (check _disko.nix)"
    warn(f"Disko will DESTROY and REFORMAT '{target_device}' as defined in {disko_path}.")

    lsblk_out = list_block_devices()
    if lsblk_out:
        console.print()
        console.print("[bold]Detected block devices:[/bold]")
        console.print(lsblk_out)
        console.print()

    if not assume_yes:
        try:
            confirm = questionary.text(
                f"Type 'YES' to wipe and partition {target_device}:",
                style=CUSTOM_STYLE,
            ).ask()
        except KeyboardInterrupt:
            console.print("\n[red][!] Disko aborted by user.[/red]")
            sys.exit(130)

        if confirm != "YES":
            error("Disko aborted by user.")
            sys.exit(1)

    info(f"Running disko on {disko_path}...")
    proc = subprocess.run(
        [
            "sudo",
            "nix",
            "--extra-experimental-features",
            "nix-command flakes",
            "run",
            "github:nix-community/disko",
            "--",
            "--mode",
            "destroy,format,mount",
            str(disko_path),
        ],
        check=False,
    )
    if proc.returncode != 0:
        error("Disko failed.")
        sys.exit(proc.returncode)

    success("Disko partitioning and mount complete!")
