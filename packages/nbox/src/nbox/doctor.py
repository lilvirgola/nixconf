"""Flake workspace health diagnostics (`nbox doctor`)."""

import datetime
import os
import subprocess
import time

from rich.markup import escape
from rich.table import Table

from nbox.flake import (
    current_system,
    detect_stack,
    get_flake_metadata,
    get_flake_outputs,
)
from nbox.ui import console, fail, info, success, warn


def _summarize_outputs(outputs: dict | None, system: str) -> dict[str, list[str]]:
    if not outputs:
        return {}
    summary: dict[str, list[str]] = {}
    for category in ("devShells", "packages", "apps", "checks", "formatter"):
        node = outputs.get(category, {})
        if isinstance(node, dict) and system in node and isinstance(node[system], dict):
            summary[category] = sorted(node[system].keys())
        elif category == "formatter" and isinstance(node, dict) and system in node:
            summary[category] = ["default"]
    return summary


def run_doctor(flake_dir: str, run_check: bool = False) -> None:
    """Inspect flake outputs, lockfile age, git tracking, direnv setup, and optional check."""
    system = current_system()
    stack = detect_stack(flake_dir)
    metadata = get_flake_metadata(flake_dir)
    outputs = get_flake_outputs(flake_dir)

    table = Table(title=f"Flake Doctor — {flake_dir}", border_style="cyan")
    table.add_column("Check", style="bold white")
    table.add_column("Status", style="cyan")
    table.add_column("Details", style="dim white")

    table.add_row("Detected stack", stack.kind, f"project={stack.name}, system={system}")

    has_lock = os.path.isfile(os.path.join(flake_dir, "flake.lock"))
    if metadata:
        desc = metadata.get("description") or "(none)"
        last_mod = metadata.get("lastModified")
        if not has_lock:
            lock_status = "[yellow]MISSING[/yellow]"
            lock_detail = "No flake.lock yet (run nix flake lock)"
        elif isinstance(last_mod, (int, float)) and last_mod > 0:
            age_days = int((time.time() - last_mod) / 86400)
            date_str = datetime.datetime.fromtimestamp(last_mod).strftime("%Y-%m-%d")
            lock_status = "[yellow]AGING[/yellow]" if age_days > 30 else "[green]OK[/green]"
            lock_detail = f"lastModified={date_str} ({age_days}d ago)"
        else:
            lock_status = "[yellow]DIRTY[/yellow]"
            lock_detail = "Uncommitted changes (timestamp omitted)"
        table.add_row("Flake metadata", "[green]OK[/green]", escape(desc))
        table.add_row("flake.lock age", lock_status, lock_detail)
    else:
        table.add_row("Flake metadata", "[red]FAIL[/red]", "nix flake metadata failed")

    out_summary = _summarize_outputs(outputs, system)
    if out_summary:
        formatted = ", ".join(f"{k}=[{','.join(v)}]" for k, v in out_summary.items())
        table.add_row("Outputs", "[green]OK[/green]", escape(formatted))
    else:
        table.add_row("Outputs", "[yellow]WARN[/yellow]", f"No outputs found for {system}")

    # Git tracking check (common Nix flake pitfall: untracked files invisible to flakes)
    git_proc = subprocess.run(
        ["git", "-C", flake_dir, "status", "--porcelain"],
        check=False,
        capture_output=True,
        text=True,
    )
    if git_proc.returncode == 0:
        untracked = [
            line[3:]
            for line in git_proc.stdout.splitlines()
            if line.startswith("?? ") and line[3:].endswith(".nix")
        ]
        if untracked:
            table.add_row("Git tracking", "[red]WARN[/red]", f"Untracked .nix files: {', '.join(untracked)}")
        else:
            dirty_count = len(git_proc.stdout.splitlines())
            detail = f"{dirty_count} modified file(s)" if dirty_count else "Clean working tree"
            table.add_row("Git tracking", "[green]OK[/green]", detail)
    else:
        table.add_row("Git tracking", "[yellow]WARN[/yellow]", "Not a git repository")

    has_envrc = os.path.isfile(os.path.join(flake_dir, ".envrc"))
    table.add_row(".envrc", "[green]OK[/green]" if has_envrc else "[yellow]MISSING[/yellow]", "direnv integration")

    gitignore_path = os.path.join(flake_dir, ".gitignore")
    has_direnv_ignore = False
    if os.path.isfile(gitignore_path):
        with open(gitignore_path, "r", encoding="utf-8", errors="ignore") as f:
            has_direnv_ignore = ".direnv" in f.read()
    table.add_row(
        ".gitignore",
        "[green]OK[/green]" if has_direnv_ignore else "[yellow]WARN[/yellow]",
        ".direnv ignored" if has_direnv_ignore else "Add .direnv/ to .gitignore",
    )

    console.print()
    console.print(table)
    console.print()

    if run_check:
        info("Running 'nix flake check'...")
        proc = subprocess.run(["nix", "flake", "check", flake_dir], check=False)
        if proc.returncode != 0:
            fail("nix flake check failed.", proc.returncode)
        success("nix flake check passed!")
    else:
        warn("Tip: run 'nbox doctor --check' to execute 'nix flake check'.")
