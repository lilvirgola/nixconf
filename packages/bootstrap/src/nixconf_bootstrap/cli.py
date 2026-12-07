"""CLI entrypoint, dynamic host picker, and subcommand dispatch for bootstrap."""

import argparse
import sys
from pathlib import Path

import questionary
from questionary import Choice, Separator
from rich.panel import Panel
from rich.table import Table

from nixconf_bootstrap import __version__
from nixconf_bootstrap.disko import run_disko
from nixconf_bootstrap.hardware import generate_hardware_nix
from nixconf_bootstrap.hosts import HostInfo, discover_hosts, group_hosts_by_category
from nixconf_bootstrap.repo import locate_or_clone_repo, stage_paths
from nixconf_bootstrap.scaffold import interactive_new_host
from nixconf_bootstrap.system import (
    apply_configuration,
    configure_password,
    detect_active_specialisation,
    detect_live_installer,
    validate_flake,
)
from nixconf_bootstrap.ui import (
    CUSTOM_STYLE,
    console,
    error,
    info,
    print_banner,
    success,
)


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser supporting install, list, and new-host."""
    parser = argparse.ArgumentParser(
        prog="bootstrap",
        description="Modular NixOS host bootstrap, provisioning, and scaffolding CLI.",
    )
    parser.add_argument("-v", "--version", action="version", version=f"bootstrap {__version__}")

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    install_p = subparsers.add_parser(
        "install",
        help="Provision, validate, and install/rebuild a NixOS host (default)",
    )
    install_p.add_argument("target", nargs="?", help="Target host name (optional positional)")
    install_p.add_argument(
        "-H",
        "--host",
        dest="host_flag",
        default=None,
        help="Target host name (skips interactive host menu)",
    )
    install_p.add_argument("-d", "--dir", default=None, help="Path to nixconf repository")
    install_p.add_argument(
        "--disko",
        action="store_true",
        help="Format & mount disk via host's _disko.nix before install (DESTRUCTIVE)",
    )
    install_p.add_argument(
        "--no-hardware",
        action="store_true",
        help="Skip hardware.nix generation on non-disko hosts",
    )
    install_p.add_argument(
        "--no-password",
        action="store_true",
        help="Skip interactive user password setup prompt",
    )
    install_p.add_argument(
        "--specialisation",
        default=None,
        help="Pass --specialisation NAME to nixos-rebuild switch (auto-detected on EAC)",
    )
    install_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Evaluate configuration without applying changes",
    )
    install_p.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Skip non-destructive confirmation prompts (disko still requires typed YES)",
    )

    list_p = subparsers.add_parser("list", help="List all dynamically discovered NixOS hosts")
    list_p.add_argument("-d", "--dir", default=None, help="Path to nixconf repository")

    new_p = subparsers.add_parser("new-host", help="Interactively scaffold a new NixOS host")
    new_p.add_argument("name", nargs="?", help="New host name")
    new_p.add_argument("-d", "--dir", default=None, help="Path to nixconf repository")

    return parser


def normalize_argv(argv: list[str] | None = None) -> list[str]:
    """Allow top-level flags (e.g. bootstrap --host laptop) to default to 'install'."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return ["install"]
    first = args[0]
    if first in {"-h", "--help", "-v", "--version"}:
        return args
    if first in {"install", "list", "new-host"}:
        return args
    if first.startswith("-"):
        return ["install", *args]
    return args


def pick_host_interactive(hosts: list[HostInfo]) -> HostInfo:
    """Prompt the user to pick an installable host grouped by category."""
    installable = [h for h in hosts if h.installable]
    if not installable:
        error("No installable hosts discovered under nixos/hosts/.")
        sys.exit(1)

    choices: list[Choice | Separator] = []
    for category, items in group_hosts_by_category(installable):
        choices.append(Separator(f"── {category} ──"))
        for host in items:
            choices.append(
                Choice(
                    title=f"{host.name:<13} [{host.storage_mode}] — {host.description}",
                    value=host.name,
                )
            )

    try:
        selected = questionary.select(
            "Select target host:",
            choices=choices,
            style=CUSTOM_STYLE,
            use_indicator=True,
        ).ask()
    except KeyboardInterrupt:
        console.print("\n[red][!] Operation cancelled.[/red]")
        sys.exit(130)

    if not selected:
        sys.exit(0)

    by_name = {h.name: h for h in hosts}
    return by_name[selected]


def cmd_list(repo_dir: Path) -> None:
    """Render a Rich table of all dynamically discovered hosts."""
    hosts = discover_hosts(repo_dir)
    if not hosts:
        error(f"No hosts found under {repo_dir}/nixos/hosts/.")
        sys.exit(1)

    table = Table(
        title="Discovered NixOS Hosts",
        title_style="bold cyan",
        border_style="bright_blue",
        header_style="bold magenta",
    )
    table.add_column("Host", style="bold green", no_wrap=True)
    table.add_column("Category", style="cyan", no_wrap=True)
    table.add_column("Arch", style="yellow", no_wrap=True)
    table.add_column("Storage", style="white")
    table.add_column("Device", style="dim", no_wrap=True)
    table.add_column("Description", style="white", overflow="fold")

    for _, items in group_hosts_by_category(hosts):
        for host in items:
            table.add_row(
                host.name,
                host.category,
                host.arch,
                host.storage_mode,
                host.disko_device or "-",
                host.description,
            )

    console.print()
    console.print(table)
    console.print(f"[dim]Repository: {repo_dir} ({len(hosts)} hosts discovered)[/dim]\n")


def print_completion_summary(host: HostInfo) -> None:
    """Render a host-specific summary panel based on discovered metadata."""
    lines = host.summary or (
        [f"Enabled modules: {', '.join(host.modules)}"] if host.modules else []
    )
    body = "\n".join(f"  • {line}" for line in lines)
    detail = f"\n\n{body}" if body else ""
    console.print()
    console.print(
        Panel(
            f"[bold green]✓[/bold green] Bootstrap completed for [bold cyan]{host.name}[/bold cyan]!\n"
            f"[dim]{host.description}[/dim]"
            f"{detail}",
            title="[bold green]Ready[/bold green]",
            border_style="green",
            padding=(1, 2),
        )
    )


def cmd_install(args: argparse.Namespace) -> None:
    """Execute the host provisioning and rebuild workflow."""
    print_banner()
    repo_dir = locate_or_clone_repo(args.dir, allow_clone=True)
    info(f"Working inside repository: [bold]{repo_dir}[/bold]")

    hosts = discover_hosts(repo_dir)
    if not hosts:
        error(f"No valid host configurations found under {repo_dir}/nixos/hosts/.")
        sys.exit(1)

    requested_host: str | None = args.host_flag or args.target
    by_name = {h.name: h for h in hosts}

    if requested_host is not None:
        if requested_host not in by_name:
            available = ", ".join(sorted(by_name))
            error(f"Unknown host '{requested_host}'. Available hosts: {available}")
            sys.exit(1)
        host = by_name[requested_host]
    elif sys.stdin.isatty():
        host = pick_host_interactive(hosts)
    else:
        error("No --host specified in non-interactive mode.")
        sys.exit(1)

    success(f"Selected target host: [bold]{host.name}[/bold] ({host.storage_mode})")

    if args.disko:
        run_disko(host, assume_yes=args.yes)

    managed_paths: list[Path] = []
    is_live = detect_live_installer()

    if host.needs_hardware_scan and not args.no_hardware and not args.disko:
        hw_path = generate_hardware_nix(host, is_live_mnt=is_live, assume_yes=args.yes)
        if hw_path is not None:
            managed_paths.append(hw_path)
    elif host.disko_native and not args.no_hardware:
        info(f"Host '{host.name}' uses declarative disko; skipping nixos-generate-config.")

    if managed_paths:
        stage_paths(repo_dir, managed_paths)

    validate_flake(repo_dir, host.name, format_paths=managed_paths)

    if not args.no_password and not args.dry_run and sys.stdin.isatty():
        configure_password(repo_dir, host.name)

    specialisation = args.specialisation
    if not is_live and specialisation is None:
        detected = detect_active_specialisation(host.modules)
        if detected:
            info(f"Detected active '{detected}' specialisation; preserving --specialisation {detected}.")
            specialisation = detected

    apply_configuration(
        repo_dir,
        host.name,
        is_live=is_live,
        specialisation=specialisation,
        dry_run=args.dry_run,
        assume_yes=args.yes,
    )

    if not args.dry_run:
        print_completion_summary(host)


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for nixconf bootstrap."""
    parser = build_parser()
    normalized = normalize_argv(argv)
    args = parser.parse_args(normalized)

    if args.command == "list":
        repo_dir = locate_or_clone_repo(args.dir, allow_clone=False)
        cmd_list(repo_dir)
    elif args.command == "new-host":
        print_banner()
        repo_dir = locate_or_clone_repo(args.dir, allow_clone=False)
        interactive_new_host(repo_dir, initial_name=args.name)
    else:
        cmd_install(args)
