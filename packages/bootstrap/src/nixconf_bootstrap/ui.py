"""Shared console styling, banner, and UI helpers for bootstrap."""

from questionary import Style
from rich.console import Console
from rich.panel import Panel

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

CATEGORY_ORDER = [
    "Workstations",
    "VMs",
    "Servers & SBC",
    "Images",
    "Other",
]


def info(message: str) -> None:
    """Print an informational message."""
    console.print(f"[bold blue]\\[*][/bold blue] {message}")


def success(message: str) -> None:
    """Print a success message."""
    console.print(f"[bold green]\\[✓][/bold green] {message}")


def warn(message: str) -> None:
    """Print a warning message."""
    console.print(f"[bold yellow]\\[!][/bold yellow] {message}")


def error(message: str) -> None:
    """Print an error message."""
    console.print(f"[bold red]\\[✗][/bold red] {message}")


def print_banner() -> None:
    """Render the nixconf bootstrap header panel."""
    console.print()
    console.print(
        Panel.fit(
            "[bold cyan]nixconf bootstrap[/bold cyan]\n"
            "[dim]Modular NixOS Host Provisioning & Flake Scaffolder[/dim]",
            border_style="cyan",
            padding=(0, 2),
        )
    )
