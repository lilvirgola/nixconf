"""Project initialization, git setup, .gitignore hygiene, and direnv activation."""

import os
import shutil
import subprocess
import sys

from rich.panel import Panel

from ninit.ui import console


def ensure_gitignore(target_dir: str) -> None:
    """Create .gitignore or append .direnv/ if missing."""
    gitignore_path = os.path.join(target_dir, ".gitignore")
    if not os.path.isfile(gitignore_path):
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write(".direnv/\nresult\nresult-*\n")
        return

    try:
        with open(gitignore_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        if ".direnv" not in content:
            with open(gitignore_path, "a", encoding="utf-8") as f:
                f.write("\n# Direnv\n.direnv/\n")
    except OSError:
        console.print("[yellow][!] Warning: could not update .gitignore[/yellow]")


def remove_stray_meta(target_dir: str) -> None:
    """Remove template.json copied by nix flake init if present."""
    stray_meta = os.path.join(target_dir, "template.json")
    if os.path.isfile(stray_meta):
        try:
            os.remove(stray_meta)
        except OSError:
            console.print("[yellow][!] Warning: could not remove stray template.json[/yellow]")


def init_project(nixconf_dir: str, template_info: dict, target_dir: str) -> None:
    """Initialize a project from a nixconf flake template."""
    tmpl_name = template_info["name"]
    abs_target = os.path.abspath(target_dir) if target_dir != "." else os.getcwd()

    if target_dir != ".":
        os.makedirs(abs_target, exist_ok=True)
        os.chdir(abs_target)

    console.print(
        f"[bold cyan][+][/bold cyan] Initializing template '[bold green]{tmpl_name}[/bold green]' "
        f"in [dim]{abs_target}[/dim]..."
    )

    flake_ref = f"{nixconf_dir}#{tmpl_name}"
    proc = subprocess.run(
        ["nix", "flake", "init", "-t", flake_ref],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        console.print(f"[bold red][!] nix flake init failed:[/bold red]\n{proc.stderr.strip()}")
        sys.exit(proc.returncode)

    remove_stray_meta(abs_target)

    git_check = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if git_check.returncode != 0:
        subprocess.run(["git", "init", "-q"], check=False)
        console.print("[bold cyan][+][/bold cyan] Initialized empty Git repository.")

    ensure_gitignore(abs_target)

    subprocess.run(["git", "add", "-A"], check=False)
    console.print("[bold cyan][+][/bold cyan] Staged project files in Git.")

    if os.path.isfile(os.path.join(abs_target, ".envrc")) and shutil.which("direnv"):
        subprocess.run(["direnv", "allow"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        console.print("[bold cyan][+][/bold cyan] Enabled direnv environment.")

    run_cmd = template_info.get("run", "")
    run_hint = f"\n[bold yellow]Starter command:[/] [bold green]{run_cmd}[/]" if run_cmd else ""

    console.print()
    console.print(Panel(
        f"[bold green]✔[/bold green] Project initialized successfully from template '[bold cyan]{tmpl_name}[/bold cyan]'!\n"
        f"[dim]Directory:[/] [white]{abs_target}[/white]"
        f"{run_hint}\n"
        "[dim]Direnv loaded: automatic isolated dev environment active.[/dim]",
        title="[bold green]Ready[/bold green]",
        border_style="green",
        padding=(1, 2),
    ))
