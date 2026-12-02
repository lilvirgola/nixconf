"""Shared terminal UI helpers and asset path discovery."""

import os
import sys

from questionary import Style
from rich.console import Console

console = Console()

CUSTOM_STYLE = Style([
    ("qmark", "fg:#89dceb bold"),
    ("question", "bold"),
    ("answer", "fg:#a6e3a1 bold"),
    ("pointer", "fg:#f38ba8 bold"),
    ("highlighted", "fg:#89b4fa bold"),
    ("selected", "fg:#a6e3a1"),
    ("instruction", "fg:#6c7086 italic"),
    ("separator", "fg:#cba6f7 bold"),
])


def info(msg: str) -> None:
    console.print(f"[bold cyan][*][/bold cyan] {msg}")


def success(msg: str) -> None:
    console.print(f"[bold green][✓][/bold green] {msg}")


def warn(msg: str) -> None:
    console.print(f"[bold yellow][!][/bold yellow] {msg}")


def fail(msg: str, code: int = 1) -> None:
    console.print(f"[bold red][✗][/bold red] {msg}")
    sys.exit(code)


def get_nix_dir() -> str:
    env_dir = os.environ.get("NBOX_NIX_DIR")
    if env_dir and os.path.isdir(env_dir):
        return env_dir

    # Installed relative to package: <out>/lib/python.../site-packages/nbox/ui.py -> <out>/share/nbox/nix
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.abspath(os.path.join(pkg_dir, "..", "..", "nix")),
        os.path.abspath(os.path.join(pkg_dir, "..", "..", "..", "..", "..", "share", "nbox", "nix")),
    ]
    for cand in candidates:
        if os.path.isdir(cand):
            return cand

    fail("Could not locate nbox Nix helpers (_oci.nix / _vm.nix). Set $NBOX_NIX_DIR.")
    return ""
