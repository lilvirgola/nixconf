"""CLI commands and interactive onboarding for kssh."""

import os
import sys

import questionary
from questionary import Choice
from rich.panel import Panel
from rich.table import Table

from kssh.config import (
    KittyPaths,
    default_paths,
    ensure_dirs,
    is_configured,
    load_templates,
    parse_configured_hosts,
    remove_profile,
    save_profile,
)
from kssh.ssh import exec_ssh, parse_target, resolve_canonical_host
from kssh.ui import CUSTOM_STYLE, console


def cmd_list(paths: KittyPaths | None = None) -> None:
    """Display configured Kitty SSH endpoints in a table."""
    p = ensure_dirs(paths)
    hosts = parse_configured_hosts(p)
    if not hosts:
        console.print(Panel(
            "[dim]No SSH endpoints configured yet. Connect to a host with 's <host>' to set one up.[/dim]",
            title="Configured Kitty SSH Endpoints",
            border_style="cyan",
        ))
        return

    table = Table(
        title="Configured Kitty SSH Endpoints",
        title_style="bold cyan",
        border_style="bright_blue",
        header_style="bold magenta",
    )
    table.add_column("Endpoint / Info", style="bold yellow")
    table.add_column("Profile Template", style="bold green")
    table.add_column("Patterns", style="dim white")
    table.add_column("Include Target", style="cyan")

    for h in hosts:
        table.add_row(
            h["info"] or "Unknown",
            h["profile"],
            h["hostname_patterns"],
            h["include"],
        )
    console.print(table)
    console.print(f"[dim]Stored in: {p.hosts_conf}[/dim]\n")


def cmd_templates(paths: KittyPaths | None = None) -> None:
    """Display available connection templates."""
    p = ensure_dirs(paths)
    templates = load_templates(p)
    table = Table(
        title="Available Connection Templates",
        title_style="bold cyan",
        border_style="bright_blue",
        header_style="bold magenta",
    )
    table.add_column("#", style="dim", justify="right")
    table.add_column("Template", style="bold green")
    table.add_column("Description", style="white")
    table.add_column("Path", style="dim")

    for idx, tmpl in enumerate(templates, 1):
        tag = " [bold cyan][default][/]" if idx == 1 else ""
        table.add_row(str(idx), f"{tmpl['name']}{tag}", tmpl["desc"], tmpl["path"])
    console.print(table)
    console.print(f"[dim]Templates directory: {p.templates_dir}[/dim]\n")


def cmd_edit(paths: KittyPaths | None = None) -> None:
    """Open ssh_hosts.conf in $EDITOR."""
    p = ensure_dirs(paths)
    editor = os.environ.get("EDITOR", "vim")
    os.execvp(editor, [editor, p.hosts_conf])


def cmd_edit_template(name: str, paths: KittyPaths | None = None) -> None:
    """Edit or create a named template in $EDITOR."""
    p = ensure_dirs(paths)
    if not name:
        console.print("[red][!] Please specify a template name: kssh --edit-template <NAME>[/red]")
        cmd_templates(p)
        sys.exit(1)
    if not name.endswith(".conf"):
        name += ".conf"
    path = os.path.join(p.templates_dir, name)
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(
                f"# Description: Custom {name[:-5]} connection profile\n"
                "remote_kitty if-needed\nshell_integration inherited\n"
            )
    editor = os.environ.get("EDITOR", "vim")
    os.execvp(editor, [editor, path])


def cmd_remove(host_to_remove: str, paths: KittyPaths | None = None) -> None:
    """Remove a saved host profile."""
    p = ensure_dirs(paths)
    if not host_to_remove:
        console.print("[red][!] Please specify a host to remove: kssh --remove <HOST>[/red]")
        sys.exit(1)

    if remove_profile(host_to_remove, p):
        console.print(
            f"[bold green]✔[/bold green] Removed profile for '[cyan]{host_to_remove}[/cyan]' "
            f"from [dim]{p.hosts_conf}[/dim]"
        )
    else:
        console.print(f"[yellow][!] No matching profile found for '{host_to_remove}'.[/yellow]")


def cmd_help() -> None:
    """Display kssh usage reference."""
    console.print(Panel.fit(
        "[bold cyan]kssh — Kitty SSH Kitten Interactive Profile Manager[/bold cyan]\n\n"
        "[bold]Usage:[/bold]\n"
        "  s [OPTIONS] [SSH_OPTIONS...] [USER@]HOST [COMMAND...]\n"
        "  kssh [OPTIONS] [SSH_OPTIONS...] [USER@]HOST [COMMAND...]\n\n"
        "[bold]Management Options:[/bold]\n"
        "  [green]-l, --list[/green]                  List all configured SSH endpoints and profiles\n"
        "  [green]-t, --templates[/green]             List all available connection templates\n"
        "  [green]-e, --edit[/green]                  Edit configured host profiles in $EDITOR\n"
        "  [green]--edit-template <NAME>[/green]      Edit or create a connection template\n"
        "  [green]-r, --remove <HOST>[/green]         Remove a host profile to re-trigger onboarding\n"
        "  [green]-h, --help[/green]                  Show this help guide\n\n"
        "[bold]Examples:[/bold]\n"
        "  s cluster                   # Connects to 'cluster' (prompts on first use)\n"
        "  s -p 2222 root@flint        # Connects with custom port/user\n"
        "  s --list                    # View formatted table of remembered hosts\n"
        "  s --templates               # Browse available connection templates\n"
        "  s --remove cluster          # Reset saved profile for 'cluster'\n",
        border_style="cyan",
    ))


def interactive_onboarding(
    host: str,
    resolved_host: str | None,
    paths: KittyPaths | None = None,
) -> None:
    """Prompt the user to assign a Kitty SSH template on first connection."""
    p = ensure_dirs(paths)
    display_name = f"[bold cyan]{host}[/]"
    if resolved_host and resolved_host != host:
        display_name += f" [dim]({resolved_host})[/dim]"

    console.print()
    console.print(Panel(
        f"🚀 [bold white]First connection to endpoint:[/] {display_name}\n"
        "[dim]Select a connection template to remember for this host:[/dim]",
        border_style="cyan",
        padding=(0, 2),
    ))

    templates = load_templates(p)
    choices = []
    for idx, tmpl in enumerate(templates, 1):
        default_tag = " (default)" if idx == 1 else ""
        choices.append(Choice(
            title=f"[{tmpl['name']:<8}] • {tmpl['desc']}{default_tag}",
            value=tmpl["name"],
        ))
    choices.append(Choice(title="[skip    ] • Connect once without saving profile", value="skip"))

    try:
        selected = questionary.select(
            "Choose connection profile:",
            choices=choices,
            style=CUSTOM_STYLE,
            use_indicator=True,
            use_shortcuts=True,
        ).ask()
    except KeyboardInterrupt:
        console.print("\n[red][!] Connection cancelled.[/red]")
        sys.exit(130)

    if not selected or selected == "skip":
        console.print("[dim]⚠ Connecting once without saving profile.[/dim]\n")
    else:
        save_profile(selected, host, resolved_host, p)
        console.print(
            f"[bold green]✔[/bold green] Configured [cyan]{host}[/cyan] with template "
            f"[bold green]{selected}[/bold green] in [dim]{p.hosts_conf}[/dim]\n"
        )


def main() -> None:
    """CLI entrypoint."""
    paths = ensure_dirs(default_paths())
    args = sys.argv[1:]

    if not args or args == ["-h"] or args == ["--help"]:
        cmd_help()
        sys.exit(0)

    if args[0] in ("-l", "--list"):
        cmd_list(paths)
        sys.exit(0)
    if args[0] in ("-t", "--templates"):
        cmd_templates(paths)
        sys.exit(0)
    if args[0] in ("-e", "--edit"):
        cmd_edit(paths)
        sys.exit(0)
    if args[0] == "--edit-template":
        name = args[1] if len(args) > 1 else ""
        cmd_edit_template(name, paths)
        sys.exit(0)
    if args[0] in ("-r", "--remove"):
        host = args[1] if len(args) > 1 else ""
        cmd_remove(host, paths)
        sys.exit(0)

    target = parse_target(args)
    if target and sys.stdin.isatty():
        bare_host = target.split("@")[-1].split(":")[0]
        resolved = resolve_canonical_host(target)
        candidates = [bare_host, target]
        if resolved and resolved != bare_host:
            candidates.append(resolved)

        if not is_configured(candidates, paths):
            interactive_onboarding(bare_host, resolved, paths)

    exec_ssh(args)
