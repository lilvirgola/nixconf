"""Shared console styling and template category ordering."""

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

CATEGORY_ORDER = [
    "Systems & General Purpose",
    "Web & Runtimes",
    "Document & Typesetting",
    "Enterprise & Languages",
    "Security & CTF",
    "Other",
]
