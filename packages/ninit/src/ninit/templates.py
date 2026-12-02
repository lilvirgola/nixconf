"""Template discovery, metadata parsing, and alias resolution."""

import json
import os
import re
import sys

from ninit.ui import CATEGORY_ORDER, console


def find_nixconf_dir() -> str:
    """Locate the nixconf root directory containing templates/."""
    env_dir = os.environ.get("NIXCONF_DIR")
    if env_dir and os.path.isdir(os.path.join(env_dir, "templates")):
        return os.path.abspath(env_dir)

    home_nixconf = os.path.expanduser("~/nixconf")
    if os.path.isdir(os.path.join(home_nixconf, "templates")):
        return home_nixconf

    etc_nixos = "/etc/nixos"
    if os.path.isdir(os.path.join(etc_nixos, "templates")):
        return etc_nixos

    cwd = os.getcwd()
    if os.path.isdir(os.path.join(cwd, "templates")) and os.path.isfile(os.path.join(cwd, "flake.nix")):
        return cwd

    console.print("[bold red][!] Could not locate nixconf templates directory.[/bold red]")
    console.print("[dim]Set $NIXCONF_DIR or ensure ~/nixconf/templates exists.[/dim]")
    sys.exit(1)


def parse_flake_nix(filepath: str) -> tuple[str, list[str], str]:
    """Extract description, aliases, and run hint comments from a template flake.nix."""
    desc = ""
    aliases: list[str] = []
    run_cmd = ""
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not desc:
                    m_desc = re.search(r'description\s*=\s*"([^"]+)"', line)
                    if m_desc:
                        desc = m_desc.group(1).strip()
                m_alias = re.match(r"^#\s*Aliases:\s*(.*)", line.strip(), re.IGNORECASE)
                if m_alias:
                    aliases.extend([a.strip() for a in m_alias.group(1).split(",") if a.strip()])
                m_run = re.match(r"^#\s*Run:\s*(.*)", line.strip(), re.IGNORECASE)
                if m_run:
                    run_cmd = m_run.group(1).strip()
    except OSError:
        return desc, aliases, run_cmd
    return desc, aliases, run_cmd


def load_templates(nixconf_dir: str) -> list[dict]:
    """Discover templates from <nixconf_dir>/templates using template.json or flake.nix fallback."""
    templates_dir = os.path.join(nixconf_dir, "templates")
    if not os.path.isdir(templates_dir):
        return []

    templates = []
    for entry in sorted(os.listdir(templates_dir)):
        entry_path = os.path.join(templates_dir, entry)
        if not os.path.isdir(entry_path) or entry.startswith("."):
            continue

        meta_file = os.path.join(entry_path, "template.json")
        if os.path.isfile(meta_file):
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                name = data.get("name", entry)
                aliases = data.get("aliases", [])
                desc = data.get("description", "")
                cat = data.get("category", "Other")
                run = data.get("run", "")
            except (OSError, json.JSONDecodeError, ValueError):
                name = entry
                aliases = []
                desc = ""
                cat = "Other"
                run = ""
        else:
            flake_path = os.path.join(entry_path, "flake.nix")
            f_desc, f_aliases, f_run = parse_flake_nix(flake_path)
            name = entry
            aliases = f_aliases
            desc = f_desc or f"{entry} template"
            cat = "Other"
            run = f_run

        templates.append({
            "name": name,
            "folder": entry,
            "aliases": aliases,
            "description": desc,
            "category": cat,
            "run": run,
            "path": entry_path,
        })

    return templates


def build_alias_map(templates: list[dict]) -> dict[str, dict]:
    """Map lowercased names, folders, and aliases to template metadata dicts."""
    alias_map: dict[str, dict] = {}
    for tmpl in templates:
        alias_map[tmpl["name"].lower()] = tmpl
        alias_map[tmpl["folder"].lower()] = tmpl
        for alias in tmpl["aliases"]:
            alias_map[alias.lower()] = tmpl
    return alias_map


def group_by_category(templates: list[dict]) -> list[tuple[str, list[dict]]]:
    """Group templates in canonical CATEGORY_ORDER (plus any extra categories)."""
    grouped: dict[str, list[dict]] = {}
    for tmpl in templates:
        cat = tmpl.get("category", "Other")
        grouped.setdefault(cat, []).append(tmpl)

    ordered: list[tuple[str, list[dict]]] = []
    seen = set()
    for cat in CATEGORY_ORDER:
        if cat in grouped:
            ordered.append((cat, grouped[cat]))
            seen.add(cat)
    for cat in sorted(grouped):
        if cat not in seen:
            ordered.append((cat, grouped[cat]))
    return ordered
