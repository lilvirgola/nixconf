"""Shared console and prompt styling for kssh."""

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
])
