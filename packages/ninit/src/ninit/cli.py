"""CLI commands and interactive prompts for ninit."""

import os
import sys

import questionary
from questionary import Choice, Separator
from rich.panel import Panel
from rich.table import Table

from ninit.scaffold import init_project
from ninit.templates import (
    build_alias_map,
    find_nixconf_dir,
    group_by_category,
    load_templates,
)
from ninit.ui import CUSTOM_STYLE, console


def cmd_list(templates: list[dict]) -> None:
    """Display available project templates in a formatted table."""
    table = Table(
        title="Available Project Templates",
        title_style="bold cyan",
        border_style="bright_blue",
        header_style="bold magenta",
    )
    table.add_column("Template", style="bold green", no_wrap=True)
    table.add_column("Aliases", style="yellow")
    table.add_column("Category", style="cyan")
    table.add_column("Description", style="white")
    table.add_column("Starter Command", style="dim green")

    for _, items in group_by_category(templates):
        for tmpl in items:
            aliases_str = ", ".join(tmpl["aliases"]) if tmpl["aliases"] else "-"
            table.add_row(
                tmpl["name"],
                aliases_str,
                tmpl["category"],
                tmpl["description"],
                tmpl["run"] or "-",
            )

    console.print()
    console.print(table)
    console.print(f"[dim]Total: {len(templates)} templates discovered in templates/ directory[/dim]\n")


def cmd_help() -> None:
    """Display ninit usage reference."""
    console.print(Panel.fit(
        "[bold cyan]ninit — Nix Project Template Initializer[/bold cyan]\n\n"
        "[bold]Usage:[/bold]\n"
        "  ninit                     Interactive template picker and project setup\n"
        "  ninit <template> [dir]    Initialize specific template in target directory\n"
        "  ninit -l, --list          List all discovered templates and aliases in a table\n"
        "  ninit -h, --help          Show this help reference\n\n"
        "[bold]Examples:[/bold]\n"
        "  ninit rust my-crate       Initialize Rust template in ./my-crate\n"
        "  ninit py my-api           Initialize Python uv template in ./my-api\n"
        "  ninit ctf-pwn challenge1  Initialize CTF pwn harness in ./challenge1\n"
        "  ninit ctf-base            Initialize CTF base in current directory\n"
        "  ninit                     Browse templates interactively with search",
        border_style="cyan",
    ))


def pick_target_directory(default_dir: str = ".") -> str:
    """Prompt the user to pick current directory or create a new directory."""
    cwd = os.getcwd()
    choices = [
        Choice(title=f"Current directory ({cwd})", value="."),
        Choice(title="Create a new directory", value="__new__"),
    ]
    try:
        selected = questionary.select(
            "Target directory:",
            choices=choices,
            style=CUSTOM_STYLE,
            use_indicator=True,
        ).ask()
    except KeyboardInterrupt:
        console.print("\n[red][!] Operation cancelled.[/red]")
        sys.exit(130)

    if not selected:
        sys.exit(0)

    if selected == "__new__":
        try:
            new_dir = questionary.text(
                "Enter new directory name:",
                style=CUSTOM_STYLE,
                validate=lambda val: True if val.strip() else "Directory name cannot be empty.",
            ).ask()
        except KeyboardInterrupt:
            console.print("\n[red][!] Operation cancelled.[/red]")
            sys.exit(130)

        if not new_dir:
            sys.exit(0)
        return new_dir.strip()

    return default_dir


def interactive_picker(templates: list[dict]) -> str:
    """Prompt the user to pick a project template grouped by category."""
    console.print()
    console.print(Panel(
        "[bold cyan]Nix Project Initializer[/bold cyan]\n"
        "[dim]Select a template to bootstrap a new workspace:[/dim]",
        border_style="cyan",
        padding=(0, 2),
    ))

    choices = []
    for cat, items in group_by_category(templates):
        choices.append(Separator(f"─ {cat} ─"))
        for tmpl in items:
            choices.append(Choice(
                title=f"[{tmpl['name']:<12}] • {tmpl['description']}",
                value=tmpl["name"],
            ))

    try:
        selected = questionary.select(
            "Choose template:",
            choices=choices,
            style=CUSTOM_STYLE,
            use_indicator=True,
            use_shortcuts=False,
        ).ask()
    except KeyboardInterrupt:
        console.print("\n[red][!] Operation cancelled.[/red]")
        sys.exit(130)

    if not selected:
        sys.exit(0)

    return selected


def main() -> None:
    """CLI entrypoint."""
    nixconf_dir = find_nixconf_dir()
    templates = load_templates(nixconf_dir)
    alias_map = build_alias_map(templates)

    args = sys.argv[1:]

    if not args:
        if not sys.stdin.isatty():
            cmd_list(templates)
            sys.exit(0)

        chosen_name = interactive_picker(templates)
        tmpl_info = alias_map.get(chosen_name.lower())
        if not tmpl_info:
            console.print(f"[red][!] Template not found: {chosen_name}[/red]")
            sys.exit(1)

        target_dir = pick_target_directory()
        init_project(nixconf_dir, tmpl_info, target_dir)
        sys.exit(0)

    first_arg = args[0]

    if first_arg in ("-h", "--help"):
        cmd_help()
        sys.exit(0)

    if first_arg in ("-l", "--list"):
        cmd_list(templates)
        sys.exit(0)

    tmpl_info = alias_map.get(first_arg.lower())
    if not tmpl_info:
        console.print(f"[bold red][!] Unknown template or alias:[/] '[yellow]{first_arg}[/yellow]'")
        console.print("[dim]Run 'ninit --list' to view all available templates and aliases.[/dim]")
        sys.exit(1)

    if len(args) > 1:
        target_dir = args[1]
    elif sys.stdin.isatty():
        target_dir = pick_target_directory()
    else:
        target_dir = "."

    init_project(nixconf_dir, tmpl_info, target_dir)
